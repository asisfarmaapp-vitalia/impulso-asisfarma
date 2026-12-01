"""Pydantic schemas for postulaciones."""

from datetime import datetime
from pydantic import BaseModel


class PostulacionCreateResponse(BaseModel):
    codigo: str
    postulante_nombre: str
    postulante_area: str
    postulante_ciudad: str
    nominado_nombre: str
    nominado_area: str
    nominado_ciudad: str
    historia: str
    gracias_opcional: str | None = None
    imagen_tipo: str | None = None
    imagen_nombre: str | None = None
    pdf_token: str
    created_at: datetime


class PostulacionAdminItem(BaseModel):
    id: int
    codigo: str
    created_at: datetime
    postulante_nombre: str
    postulante_area: str
    postulante_ciudad: str
    nominado_nombre: str
    nominado_area: str
    nominado_ciudad: str
    imagen_tipo: str | None


class TopNominadoItem(BaseModel):
    puesto: int
    nombre_completo: str
    cargo: str = ""
    departamento: str
    ciudad: str
    total_postulaciones: int


class PostulacionListResponse(BaseModel):
    items: list[PostulacionAdminItem]
    total: int
    page: int
    page_size: int
    top_ranking: list[TopNominadoItem] = []


class PostulacionAdminDetail(BaseModel):
    id: int
    codigo: str
    created_at: datetime
    postulante_nombre: str
    postulante_area: str
    postulante_ciudad: str
    nominado_nombre: str
    nominado_area: str
    nominado_ciudad: str
    historia: str
    gracias_opcional: str | None
    imagen_tipo: str | None
    imagen_nombre: str | None
    imagen_url: str | None
    autorizaciones: dict
    version_autorizaciones: str
    version_plantilla_pdf: str


class ClearPostulacionesResponse(BaseModel):
    deleted: int
    photos_deleted: int
    message: str
