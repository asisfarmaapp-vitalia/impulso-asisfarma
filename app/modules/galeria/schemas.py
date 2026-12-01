"""Pydantic schemas for local gallery."""

from datetime import datetime
from pydantic import BaseModel, Field


GALLERY_CATEGORIES = [
    "Agradecimiento",
    "Trabajo en equipo",
    "Compañerismo",
    "Liderazgo",
    "Celebración",
    "Admiración",
    "Solidaridad",
    "Compromiso",
    "Inspiración",
    "Avatares",
]

GALLERY_TYPES = {"avatar", "ilustracion", "gif", "sticker"}


class GaleriaPublicItem(BaseModel):
    public_id: str
    tipo: str
    categoria: str
    nombre: str
    url: str
    mime_type: str


class GaleriaPublicResponse(BaseModel):
    categorias: list[str]
    items: list[GaleriaPublicItem]


class GaleriaAdminItem(BaseModel):
    id: int
    public_id: str
    tipo: str
    categoria: str
    nombre: str
    url: str
    mime_type: str
    tamano_bytes: int
    ancho: int
    alto: int
    origen: str
    licencia: str
    atribucion: str
    activo: bool
    created_at: datetime


class GaleriaPatchRequest(BaseModel):
    activo: bool | None = None
    categoria: str | None = Field(default=None, max_length=64)
    nombre: str | None = Field(default=None, min_length=1, max_length=160)


class GiphyGifSchema(BaseModel):
    id: str
    title: str
    preview_url: str
    download_url: str


class GiphySearchResponse(BaseModel):
    enabled: bool
    provider: str = ""
    items: list[GiphyGifSchema]


class GiphySelectRequest(BaseModel):
    giphy_id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(default="GIF de GIPHY", max_length=160)
    url: str = Field(..., min_length=10, max_length=512)


class GaleriaBulkUploadResponse(BaseModel):
    uploaded: int
    failed: list[str]
    items: list[GaleriaAdminItem]
    message: str
