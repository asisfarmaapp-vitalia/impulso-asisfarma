"""Pydantic schemas for colaboradores and Excel import."""

from datetime import datetime
from pydantic import BaseModel, Field


class ColaboradorPublicItem(BaseModel):
    public_id: str
    nombre_completo: str
    cargo: str = ""
    departamento: str = ""
    area: str
    ciudad: str


class ColaboradorSearchResponse(BaseModel):
    items: list[ColaboradorPublicItem]


class ColaboradorAdminItem(BaseModel):
    id: int
    public_id: str
    codigo_empleado: str
    nombre_completo: str
    cargo: str
    area: str
    departamento: str
    ciudad: str
    activo: bool
    updated_at: datetime


class ColaboradorListResponse(BaseModel):
    items: list[ColaboradorAdminItem]
    total: int
    page: int
    page_size: int


class ImportRowIssue(BaseModel):
    fila: int
    nombre_completo: str
    tipo: str  # "error" | "duplicado"
    mensaje: str


class ImportPreviewRow(BaseModel):
    fila: int
    nombre_completo: str
    cargo: str
    area: str
    departamento: str
    ciudad: str
    estado: str
    accion: str  # "nuevo" | "actualizar" | "sin_cambios"


class ImportValidationResponse(BaseModel):
    import_token: str
    nombre_archivo: str
    total_filas: int
    registros_nuevos: int
    registros_actualizados: int
    registros_sin_cambios: int
    registros_invalidos: int
    registros_duplicados: int
    puede_confirmar: bool
    errores: list[ImportRowIssue]
    muestra_cambios: list[ImportPreviewRow]


class ImportConfirmRequest(BaseModel):
    import_token: str = Field(..., min_length=16, max_length=128)


class ImportConfirmResponse(BaseModel):
    importacion_id: int
    nombre_archivo: str
    total_registros: int
    registros_nuevos: int
    registros_actualizados: int
    registros_sin_cambios: int
    registros_invalidos: int
    resultado: str


class ImportacionHistoryItem(BaseModel):
    id: int
    nombre_archivo: str
    total_registros: int
    registros_nuevos: int
    registros_actualizados: int
    registros_sin_cambios: int
    registros_invalidos: int
    resultado: str
    created_at: datetime


class ClearMasterResponse(BaseModel):
    deleted: int
    deactivated: int
    message: str


class FaltantesSeriesItem(BaseModel):
    label: str
    count: int


class FaltantesParticiparResponse(BaseModel):
    items: list[ColaboradorAdminItem]
    total: int
    total_activos: int
    total_participaron: int
    total_faltantes: int
    page: int
    page_size: int
    por_ciudad: list[FaltantesSeriesItem] = []
    por_departamento: list[FaltantesSeriesItem] = []
