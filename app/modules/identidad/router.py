"""HTTP routers for Identidad AsisFarma public survey and admin management."""

import base64
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import RateLimitError
from app.core.security import get_client_ip, rate_limiter
from app.modules.administracion.schemas import QrInfoResponse
from app.modules.autenticacion.dependencies import (
    AdminContext,
    require_admin_csrf,
    require_admin_session,
)
from app.modules.identidad.schemas import (
    ClearIdentidadResponse,
    IdentidadCheckResponse,
    IdentidadCreateRequest,
    IdentidadCreateResponse,
    IdentidadListResponse,
)
from app.modules.identidad.service import IdentidadService
from app.services.qr_service import generate_qr_png_bytes, generate_qr_printable_pdf


public_router = APIRouter(prefix="/api/v1/identidad", tags=["identidad-public"])
admin_router = APIRouter(prefix="/api/v1/admin/identidad", tags=["identidad-admin"])


def _identidad_public_url() -> str:
    return f"{get_settings().PUBLIC_BASE_URL.rstrip('/')}/identidad-asisfarma"


@public_router.get("/estado/{public_id}", response_model=IdentidadCheckResponse)
def verificar_participacion_identidad(
    public_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"identidad_chk:{ip}", max_requests=60, window_seconds=60):
        raise RateLimitError("Demasiadas consultas seguidas. Espera unos segundos.")
    return IdentidadService(db).check_colaborador_participacion(public_id)


@public_router.post("", response_model=IdentidadCreateResponse)
def crear_frase_identidad(
    payload: IdentidadCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"identidad_post:{ip}", max_requests=30, window_seconds=60):
        raise RateLimitError("Demasiados envíos seguidos. Espera unos segundos.")
    return IdentidadService(db).create_frase(
        colaborador_public_id=payload.colaborador_public_id,
        frase=payload.frase,
        inspiracion=payload.inspiracion,
        clave_idempotencia=payload.clave_idempotencia,
    )


@admin_router.get("", response_model=IdentidadListResponse)
def listar_frases_admin(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=120),
    departamento: str | None = Query(default=None, max_length=160),
    ciudad: str | None = Query(default=None, max_length=120),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return IdentidadService(db).list_admin(
        page=page,
        page_size=page_size,
        search=q,
        departamento=departamento,
        ciudad=ciudad,
    )


@admin_router.get("/excel")
async def descargar_identidad_excel(
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    content = await run_in_threadpool(IdentidadService(db).export_excel)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="IMPULSO_Identidad_Asisfarma.xlsx"'},
    )


@admin_router.delete("", response_model=ClearIdentidadResponse)
def eliminar_todas_frases_identidad(
    request: Request,
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    return IdentidadService(db).clear_all(ip_origen=ip)


@admin_router.get("/qr", response_model=QrInfoResponse)
async def obtener_qr_identidad(_: AdminContext = Depends(require_admin_session)):
    url = _identidad_public_url()
    png_bytes = await run_in_threadpool(generate_qr_png_bytes, url, 12)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return QrInfoResponse(url=url, png_data_url=f"data:image/png;base64,{b64}")


@admin_router.get("/qr/png")
async def descargar_qr_identidad_png(_: AdminContext = Depends(require_admin_session)):
    url = _identidad_public_url()
    png_bytes = await run_in_threadpool(generate_qr_png_bytes, url, 16)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="Identidad_Asisfarma_QR.png"'},
    )


@admin_router.get("/qr/pdf")
async def descargar_qr_identidad_pdf(_: AdminContext = Depends(require_admin_session)):
    url = _identidad_public_url()
    pdf_bytes = await run_in_threadpool(
        generate_qr_printable_pdf,
        url,
        "Identidad AsisFarma",
        "Escanea este código QR para postular tu consigna institucional",
        False,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Identidad_Asisfarma_QR.pdf"'},
    )
