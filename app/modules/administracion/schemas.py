"""Pydantic schemas for admin dashboard, disk usage, catalogs, and QR."""

from datetime import datetime
from pydantic import BaseModel


class DiskUsageSchema(BaseModel):
    total_bytes: int
    used_bytes: int
    free_bytes: int
    used_percent: float
    status: str  # "ok" | "warning" | "critical"
    warning_percent: int
    critical_percent: int


class SeriesItem(BaseModel):
    label: str
    count: int


class DashboardResponse(BaseModel):
    total_postulaciones: int
    total_colaboradores_activos: int
    colaboradores_que_nominan: int
    colaboradores_nominados: int
    postulaciones_periodo: int
    postulaciones_con_imagen: int
    postulaciones_sin_imagen: int
    disco: DiskUsageSchema
    por_mes: list[SeriesItem]
    por_area: list[SeriesItem]
    por_ciudad: list[SeriesItem]


class CatalogosFilterResponse(BaseModel):
    areas: list[str]
    ciudades: list[str]
    departamentos: list[str] = []


class QrInfoResponse(BaseModel):
    url: str
    png_data_url: str


class AuditoriaItem(BaseModel):
    id: int
    evento: str
    detalle: str
    ip_origen: str
    created_at: datetime
