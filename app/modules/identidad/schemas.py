"""Pydantic schemas for Identidad AsisFarma."""

from datetime import datetime
from pydantic import BaseModel, Field


class IdentidadCheckResponse(BaseModel):
    ya_participo: bool
    mensaje: str = ""


class IdentidadCreateRequest(BaseModel):
    colaborador_public_id: str = Field(..., min_length=4, max_length=64)
    frase: str = Field(..., min_length=1, max_length=10)
    inspiracion: str = Field(..., min_length=10, max_length=500)
    clave_idempotencia: str = Field(..., min_length=8, max_length=64)


class IdentidadCreateResponse(BaseModel):
    codigo: str
    colaborador_nombre: str
    colaborador_area: str
    colaborador_ciudad: str
    frase: str
    inspiracion: str
    created_at: datetime


class IdentidadAdminItem(BaseModel):
    id: int
    codigo: str
    created_at: datetime
    colaborador_nombre: str
    colaborador_cargo: str
    colaborador_area: str
    colaborador_departamento: str
    colaborador_ciudad: str
    frase: str
    inspiracion: str


class IdentidadListResponse(BaseModel):
    items: list[IdentidadAdminItem]
    total: int
    page: int
    page_size: int


class ClearIdentidadResponse(BaseModel):
    deleted: int
    message: str
