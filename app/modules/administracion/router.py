"""HTTP router for admin dashboard, catalogs, audit log, and QR endpoints."""

import base64
from fastapi import APIRouter, Depends, Query, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.modules.administracion.schemas import (
    AuditoriaItem,
    CatalogosFilterResponse,
    DashboardResponse,
    QrInfoResponse,
)
from app.modules.administracion.service import AdministracionService
from app.modules.autenticacion.dependencies import AdminContext, require_admin_session
from app.services.qr_service import generate_qr_png_bytes, generate_qr_printable_pdf


router = APIRouter(prefix="/api/v1/admin", tags=["admin-general"])


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard_admin(
    fecha_desde: str | None = Query(default=None, max_length=10),
    fecha_hasta: str | None = Query(default=None, max_length=10),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return AdministracionService(db).get_dashboard(fecha_desde=fecha_desde, fecha_hasta=fecha_hasta)


@router.get("/catalogos", response_model=CatalogosFilterResponse)
def catalogos_filtros(
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return AdministracionService(db).get_filter_catalogs()


@router.get("/auditoria", response_model=list[AuditoriaItem])
def auditoria_admin(
    limit: int = Query(default=50, ge=1, le=200),
    _: AdminContext = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    return AdministracionService(db).list_auditoria(limit=limit)


@router.get("/qr", response_model=QrInfoResponse)
async def obtener_qr_info(_: AdminContext = Depends(require_admin_session)):
    url = get_settings().PUBLIC_BASE_URL.rstrip("/")
    png_bytes = await run_in_threadpool(generate_qr_png_bytes, url, 12)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return QrInfoResponse(url=url, png_data_url=f"data:image/png;base64,{b64}")


@router.get("/qr/png")
async def descargar_qr_png(_: AdminContext = Depends(require_admin_session)):
    url = get_settings().PUBLIC_BASE_URL.rstrip("/")
    png_bytes = await run_in_threadpool(generate_qr_png_bytes, url, 24)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="IMPULSO_QR.png"'},
    )


@router.get("/qr/pdf")
async def descargar_qr_pdf(_: AdminContext = Depends(require_admin_session)):
    url = get_settings().PUBLIC_BASE_URL.rstrip("/")
    pdf_bytes = await run_in_threadpool(generate_qr_printable_pdf, url)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="IMPULSO_QR_Imprimible.pdf"'},
    )
