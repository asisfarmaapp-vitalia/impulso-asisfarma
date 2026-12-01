"""SQLAlchemy models for colaboradores and importaciones."""

from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now
from app.modules.catalogos.models import Area, Ciudad


class Colaborador(Base):
    __tablename__ = "colaboradores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    codigo_empleado: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    nombres: Mapped[str] = mapped_column(String(120), nullable=False)
    apellidos: Mapped[str] = mapped_column(String(120), nullable=False)
    nombre_completo: Mapped[str] = mapped_column(String(245), nullable=False)
    nombre_normalizado: Mapped[str] = mapped_column(String(245), nullable=False, index=True)
    cargo: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    departamento: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    area_id: Mapped[int] = mapped_column(Integer, ForeignKey("areas.id", ondelete="RESTRICT"), nullable=False)
    ciudad_id: Mapped[int] = mapped_column(Integer, ForeignKey("ciudades.id", ondelete="RESTRICT"), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    area: Mapped[Area] = relationship("Area", lazy="joined")
    ciudad: Mapped[Ciudad] = relationship("Ciudad", lazy="joined")

    __table_args__ = (
        Index("ix_colaboradores_activo_nombre", "activo", "nombre_normalizado"),
    )


class Importacion(Base):
    __tablename__ = "importaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre_archivo: Mapped[str] = mapped_column(String(255), nullable=False)
    total_registros: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    registros_nuevos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    registros_actualizados: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    registros_sin_cambios: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    registros_invalidos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resultado: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
