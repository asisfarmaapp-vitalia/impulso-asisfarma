"""HTTP routers for public and admin postulaciones and PDF downloads."""

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppError, RateLimitError
from app.core.security import get_client_ip, rate_limiter
from app.modules.autenticacion.dependencies import AdminContext, require_admin_csrf, require_admin_session
from app.modules.postulaciones.schemas import (
    ClearPostulacionesResponse,
    PostulacionAdminDetail,
    PostulacionCreateResponse,
    PostulacionListResponse,
)
from app.modules.postulaciones.service import PostulacionService


public_router = APIRouter(prefix="/api/v1/postulaciones", tags=["postulaciones-public"])
admin_router = APIRouter(prefix="/api/v1/admin/postulaciones", tags=["postulaciones-admin"])


@public_router.post("", response_model=PostulacionCreateResponse)
async def crear_postulacion(
    request: Request,
    postulante_public_id: str = Form(...),
    nominado_public_id: str = Form(...),
    historia: str = Form(...),
    gracias_opcional: str | None = Form(default=None),
    real_confirmado: bool = Form(...),
    consentimiento_comunicacion: bool = Form(default=False),
    clave_idempotencia: str = Form(...),
    galeria_imagen_public_id: str | None = Form(default=None),
    foto: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"create_post:{ip}", max_requests=40, window_seconds=60):
        raise RateLimitError("Demasiados envíos en poco tiempo. Espera unos segundos.")

    settings = get_settings()
    foto_bytes: bytes | None = None
    if foto is not None and foto.filename:
        foto_bytes = await foto.read(settings.max_upload_bytes + 1)
        if len(foto_bytes) > settings.max_upload_bytes:
            raise AppError(f"La imagen supera el tamaño máximo permitido de {settings.MAX_UPLOAD_MB} MB.")

    return await run_in_threadpool(
        PostulacionService(db).create_postulacion,
        postulante_public_id=postulante_public_id,
        nominado_public_id=nominado_public_id,
        historia=historia,
        gracias_opcional=gracias_opcional,
        real_confirmado=real_confirmado,
        consentimiento_comunicacion=consentimiento_comunicacion,
        clave_idempotencia=clave_idempotencia,
        galeria_imagen_public_id=galeria_imagen_public_id,
        foto_bytes=foto_bytes,
    )


@public_router.get("/pdf/{token}")
async def descargar_pdf_publico(
    token: str,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"dl_pdf:{ip}", max_requests=60, window_seconds=60):
        raise RateLimitError("Demasiadas descargas en poco tiempo.")

    filename, pdf_bytes = await run_in_threadpool(PostulacionService(db).generate_pdf_by_token, token)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@admin_router.get("", response_model=PostulacionListResponse)
def listar_postulaciones_admin(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    codigo: str | None = Query(default=None, max_length=32),
    fecha_desde: str | None = Query(default=None, max_length=10),
    fecha_hasta: str | None = Query(default=None, max_length=10),
    postulante: str | None = Query(default=None, max_length=120),
    nominado: str | None = Query(default=None, max_length=120),
    postulante_area: str | None = Query(default=None, max_length=120),
    nominado_area: str | None = Query(default=None, max_length=120),
    nominado_departamento: str | None = Query(default=None, max_length=160),
    postulante_ciudad: str | None = Query(default=None, max_length=120),
    nominado_ciudad: str | None = Query(default=None, max_length=120),
    imagen_tipo: str | None = Query(default=None, max_length=32),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return PostulacionService(db).list_admin(
        page=page,
        page_size=page_size,
        codigo=codigo,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        postulante=postulante,
        nominado=nominado,
        postulante_area=postulante_area,
        nominado_area=nominado_area,
        nominado_departamento=nominado_departamento,
        postulante_ciudad=postulante_ciudad,
        nominado_ciudad=nominado_ciudad,
        imagen_tipo=imagen_tipo,
        sort_dir=sort_dir,
    )


@admin_router.get("/excel")
async def descargar_postulaciones_excel(
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    content = await run_in_threadpool(PostulacionService(db).export_all_excel)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="IMPULSO_Postulaciones.xlsx"'},
    )


@admin_router.get("/pdf-masivo")
async def descargar_pdfs_masivo(
    request: Request,
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    zip_path = await run_in_threadpool(PostulacionService(db).export_all_pdfs_zip, ip)
    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename="IMPULSO_Tarjetas_PDF.zip",
        background=BackgroundTask(lambda p: p.unlink(missing_ok=True), zip_path),
    )


@admin_router.get("/{postulacion_id}", response_model=PostulacionAdminDetail)
def detalle_postulacion_admin(
    postulacion_id: int,
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return PostulacionService(db).get_admin_detail(postulacion_id)


@admin_router.get("/{postulacion_id}/pdf")
async def descargar_pdf_admin(
    postulacion_id: int,
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    filename, pdf_bytes = await run_in_threadpool(PostulacionService(db).generate_pdf_by_id, postulacion_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@admin_router.get("/{postulacion_id}/imagen")
def obtener_imagen_postulacion_admin(
    postulacion_id: int,
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    mime_type, path = PostulacionService(db).get_admin_image_path(postulacion_id)
    return FileResponse(path=path, media_type=mime_type)


@admin_router.delete("", response_model=ClearPostulacionesResponse)
def eliminar_todas_postulaciones_admin(
    request: Request,
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    return PostulacionService(db).clear_all_postulaciones(ip_origen=ip)
