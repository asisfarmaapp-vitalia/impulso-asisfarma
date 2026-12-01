"""SQLAlchemy model for postulaciones (immutable historical recognition records)."""

from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now
from app.modules.colaboradores.models import Colaborador
from app.modules.galeria.models import Imagen


class Postulacion(Base):
    __tablename__ = "postulaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    postulante_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("colaboradores.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    nominado_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("colaboradores.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    postulante_nombre_historico: Mapped[str] = mapped_column(String(245), nullable=False)
    postulante_area_historica: Mapped[str] = mapped_column(String(120), nullable=False)
    postulante_ciudad_historica: Mapped[str] = mapped_column(String(120), nullable=False)

    nominado_nombre_historico: Mapped[str] = mapped_column(String(245), nullable=False)
    nominado_area_historica: Mapped[str] = mapped_column(String(120), nullable=False)
    nominado_ciudad_historica: Mapped[str] = mapped_column(String(120), nullable=False)

    historia: Mapped[str] = mapped_column(Text, nullable=False)
    gracias_opcional: Mapped[str | None] = mapped_column(Text, nullable=True)

    imagen_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("imagenes.id", ondelete="RESTRICT"), nullable=True
    )

    autorizaciones: Mapped[str] = mapped_column(Text, nullable=False)
    version_autorizaciones: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    version_plantilla_pdf: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    clave_idempotencia: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    postulante: Mapped[Colaborador] = relationship("Colaborador", foreign_keys=[postulante_id])
    nominado: Mapped[Colaborador] = relationship("Colaborador", foreign_keys=[nominado_id])
    imagen: Mapped[Imagen | None] = relationship("Imagen", lazy="joined")

    __table_args__ = (
        CheckConstraint("postulante_id != nominado_id", name="ck_postulante_diff_nominado"),
        Index("ix_postulaciones_created_at_desc", "created_at"),
    )
