"""SQLAlchemy model for imagenes (user uploads and local gallery)."""

from datetime import datetime
from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import utc_now


class Imagen(Base):
    __tablename__ = "imagenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    tipo: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    categoria: Mapped[str] = mapped_column(String(64), nullable=False, default="General", index=True)
    nombre: Mapped[str] = mapped_column(String(160), nullable=False)
    ruta_relativa: Mapped[str] = mapped_column(String(500), nullable=False)
    ruta_fotograma_pdf: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    tamano_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ancho: Mapped[int] = mapped_column(Integer, nullable=False)
    alto: Mapped[int] = mapped_column(Integer, nullable=False)
    hash_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    origen: Mapped[str] = mapped_column(String(64), nullable=False, default="local")
    licencia: Mapped[str] = mapped_column(String(160), nullable=False, default="Uso interno")
    atribucion: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
