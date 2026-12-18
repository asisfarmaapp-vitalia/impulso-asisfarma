"""SQLAlchemy model for Identidad AsisFarma institutional slogan submissions."""

from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now
from app.modules.colaboradores.models import Colaborador


class IdentidadFrase(Base):
    __tablename__ = "identidad_frases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    colaborador_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("colaboradores.id", ondelete="RESTRICT"), nullable=False, unique=True, index=True
    )

    colaborador_nombre_historico: Mapped[str] = mapped_column(String(245), nullable=False)
    colaborador_cargo_historico: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    colaborador_area_historica: Mapped[str] = mapped_column(String(120), nullable=False)
    colaborador_departamento_historico: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    colaborador_ciudad_historica: Mapped[str] = mapped_column(String(120), nullable=False)

    frase: Mapped[str] = mapped_column(String(250), nullable=False)
    inspiracion: Mapped[str] = mapped_column(String(520), nullable=False, default="")
    clave_idempotencia: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    colaborador: Mapped[Colaborador] = relationship("Colaborador", foreign_keys=[colaborador_id])
