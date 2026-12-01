"""HTTP routers for public and admin local gallery."""

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppError, RateLimitError
from app.core.security import get_client_ip, rate_limiter
from app.modules.autenticacion.dependencies import (
    AdminContext,
    require_admin_csrf,
    require_admin_session,
)
from app.modules.galeria.schemas import (
    GaleriaAdminItem,
    GaleriaBulkUploadResponse,
    GaleriaPatchRequest,
    GaleriaPublicItem,
    GaleriaPublicResponse,
    GiphySearchResponse,
    GiphySelectRequest,
)
from app.modules.galeria.service import GaleriaService


public_router = APIRouter(prefix="/api/v1/galeria", tags=["galeria-public"])
admin_router = APIRouter(prefix="/api/v1/admin/galeria", tags=["galeria-admin"])


@public_router.get("", response_model=GaleriaPublicResponse)
def listar_galeria_publica(
    categoria: str | None = Query(default=None, max_length=64),
    tipo: str | None = Query(default=None, max_length=32),
    db: Session = Depends(get_db),
):
    return GaleriaService(db).list_public(categoria=categoria, tipo=tipo)


@public_router.get("/media/{public_id}")
def obtener_media_galeria(public_id: str, db: Session = Depends(get_db)):
    img, path = GaleriaService(db).get_public_media(public_id)
    return FileResponse(
        path=path,
        media_type=img.mime_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@public_router.get("/giphy/buscar", response_model=GiphySearchResponse)
async def buscar_gifs_giphy(
    request: Request,
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=12, ge=1, le=24),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"giphy_search:{ip}", max_requests=40, window_seconds=60):
        raise RateLimitError("Has realizado muchas búsquedas de GIFs seguidas. Espera un momento.")
    return await run_in_threadpool(GaleriaService(db).search_giphy, q, limit)


@public_router.post("/giphy/seleccionar", response_model=GaleriaPublicItem)
async def seleccionar_gif_giphy(
    payload: GiphySelectRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"giphy_select:{ip}", max_requests=20, window_seconds=60):
        raise RateLimitError("Has seleccionado demasiados GIFs seguidos. Espera un momento.")
    return await run_in_threadpool(
        GaleriaService(db).select_giphy_gif,
        payload.giphy_id,
        payload.title,
        payload.url,
    )


@admin_router.get("", response_model=list[GaleriaAdminItem])
def listar_galeria_admin(
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return GaleriaService(db).list_admin()


@admin_router.post("", response_model=GaleriaAdminItem)
async def crear_recurso_galeria(
    request: Request,
    file: UploadFile = File(...),
    tipo: str = Form(...),
    categoria: str = Form(...),
    nombre: str = Form(...),
    origen: str = Form(default="Propia Asisfarma"),
    licencia: str = Form(default="Uso corporativo interno"),
    atribucion: str = Form(default=""),
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        raise AppError(f"El archivo excede {settings.MAX_UPLOAD_MB} MB.")

    ip = get_client_ip(request)
    return GaleriaService(db).create_admin_asset(
        raw_bytes=raw_bytes,
        tipo=tipo,
        categoria=categoria,
        nombre=nombre,
        origen=origen,
        licencia=licencia,
        atribucion=atribucion,
        ip_origen=ip,
    )


@admin_router.post("/masivo", response_model=GaleriaBulkUploadResponse)
async def crear_recursos_galeria_masivo(
    request: Request,
    files: list[UploadFile] = File(...),
    tipo: str = Form(default="avatar"),
    categoria: str = Form(default="Avatares"),
    origen: str = Form(default="Propia Asisfarma"),
    licencia: str = Form(default="Uso corporativo interno"),
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if len(files) > 100:
        raise AppError("Puedes subir hasta 100 archivos por lote.")

    loaded: list[tuple[str, bytes]] = []
    for f in files:
        raw_bytes = await f.read(settings.max_upload_bytes + 1)
        loaded.append((f.filename or "avatar.png", raw_bytes))

    ip = get_client_ip(request)
    return await run_in_threadpool(
        GaleriaService(db).create_admin_assets_bulk,
        loaded,
        tipo,
        categoria,
        origen,
        licencia,
        ip,
    )


@admin_router.patch("/{imagen_id}", response_model=GaleriaAdminItem)
def actualizar_recurso_galeria(
    imagen_id: int,
    payload: GaleriaPatchRequest,
    request: Request,
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    return GaleriaService(db).update_admin_asset(imagen_id, payload, ip_origen=ip)
