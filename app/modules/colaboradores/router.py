"""HTTP routers for public search and admin collaborator management."""

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import RateLimitError
from app.core.security import get_client_ip, rate_limiter
from app.modules.autenticacion.dependencies import (
    AdminContext,
    require_admin_csrf,
    require_admin_session,
)
from app.modules.colaboradores.schemas import (
    ClearMasterResponse,
    ColaboradorListResponse,
    ColaboradorSearchResponse,
    FaltantesParticiparResponse,
    ImportacionHistoryItem,
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportValidationResponse,
)
from app.modules.colaboradores.service import ColaboradorService
from app.services.excel_service import build_collaborators_template_xlsx


public_router = APIRouter(prefix="/api/v1/colaboradores", tags=["colaboradores-public"])
admin_router = APIRouter(prefix="/api/v1/admin/colaboradores", tags=["colaboradores-admin"])


@public_router.get("/buscar", response_model=ColaboradorSearchResponse)
def buscar_colaboradores(
    request: Request,
    q: str = Query(..., min_length=1, max_length=120),
    exclude: str | None = Query(default=None, max_length=64),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"search_col:{ip}", max_requests=90, window_seconds=60):
        raise RateLimitError("Has realizado demasiadas búsquedas seguidas. Espera unos segundos.")

    items = ColaboradorService(db).search_public(query=q, exclude_public_id=exclude)
    return ColaboradorSearchResponse(items=items)


@admin_router.get("", response_model=ColaboradorListResponse)
def listar_colaboradores(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=120),
    activo: bool | None = Query(default=None),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return ColaboradorService(db).list_admin(page=page, page_size=page_size, search=q, activo=activo)


@admin_router.get("/plantilla")
async def descargar_plantilla_excel(
    _: AdminContext = Depends(require_admin_session),
):
    content = await run_in_threadpool(build_collaborators_template_xlsx)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="IMPULSO_Plantilla_Colaboradores.xlsx"'},
    )


@admin_router.post("/importar/validar", response_model=ImportValidationResponse)
async def validar_importacion_excel(
    file: UploadFile = File(...),
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        from app.core.exceptions import AppError

        raise AppError(f"El archivo excede el tamaño máximo permitido de {settings.MAX_UPLOAD_MB} MB.")

    filename = file.filename or "colaboradores.xlsx"
    return await run_in_threadpool(ColaboradorService(db).validate_import, filename, raw_bytes)


@admin_router.post("/importar/confirmar", response_model=ImportConfirmResponse)
def confirmar_importacion_excel(
    payload: ImportConfirmRequest,
    request: Request,
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    return ColaboradorService(db).confirm_import(payload.import_token, ip_origen=ip)


@admin_router.get("/importaciones", response_model=list[ImportacionHistoryItem])
def historial_importaciones(
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return ColaboradorService(db).list_importaciones()


@admin_router.delete("/maestro", response_model=ClearMasterResponse)
def limpiar_maestro_colaboradores(
    request: Request,
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    return ColaboradorService(db).clear_master(ip_origen=ip)


@admin_router.get("/faltantes", response_model=FaltantesParticiparResponse)
def listar_faltantes_participar(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    area: str | None = Query(default=None, max_length=120),
    departamento: str | None = Query(default=None, max_length=160),
    ciudad: str | None = Query(default=None, max_length=120),
    q: str | None = Query(default=None, max_length=120),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return ColaboradorService(db).list_faltantes_participar(
        area=area,
        departamento=departamento,
        ciudad=ciudad,
        search=q,
        page=page,
        page_size=page_size,
    )


@admin_router.get("/faltantes/excel")
async def descargar_faltantes_excel(
    area: str | None = Query(default=None, max_length=120),
    departamento: str | None = Query(default=None, max_length=160),
    ciudad: str | None = Query(default=None, max_length=120),
    q: str | None = Query(default=None, max_length=120),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    content = await run_in_threadpool(
        ColaboradorService(db).export_faltantes_excel,
        area,
        departamento,
        ciudad,
        q,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="IMPULSO_Faltantes_Por_Participar.xlsx"'},
    )
