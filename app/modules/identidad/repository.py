"""Repository for Identidad AsisFarma phrases."""

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.text import tokenize_search
from app.modules.identidad.models import IdentidadFrase


class IdentidadRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_colaborador_id(self, colaborador_id: int) -> IdentidadFrase | None:
        return self.db.scalar(select(IdentidadFrase).where(IdentidadFrase.colaborador_id == colaborador_id))

    def get_by_idempotency_key(self, key: str) -> IdentidadFrase | None:
        return self.db.scalar(select(IdentidadFrase).where(IdentidadFrase.clave_idempotencia == key))

    def next_codigo(self) -> str:
        max_id = self.db.scalar(select(func.max(IdentidadFrase.id))) or 0
        return f"IDN-{max_id + 1:06d}"

    def list_filtered(
        self,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        departamento: str | None = None,
        ciudad: str | None = None,
    ) -> tuple[list[IdentidadFrase], int]:
        stmt = select(IdentidadFrase)
        count_stmt = select(func.count(IdentidadFrase.id))

        filters = []
        if departamento:
            filters.append(IdentidadFrase.colaborador_departamento_historico == departamento.strip())
        if ciudad:
            filters.append(IdentidadFrase.colaborador_ciudad_historica == ciudad.strip())
        if search:
            for tok in tokenize_search(search):
                filters.append(
                    or_(
                        IdentidadFrase.colaborador_nombre_historico.ilike(f"%{tok}%"),
                        IdentidadFrase.frase.ilike(f"%{tok}%"),
                        IdentidadFrase.codigo.ilike(f"%{tok}%"),
                    )
                )

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        total = self.db.scalar(count_stmt) or 0
        stmt = (
            stmt.order_by(IdentidadFrase.created_at.desc(), IdentidadFrase.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def list_all_for_export(self) -> list[IdentidadFrase]:
        stmt = select(IdentidadFrase).order_by(IdentidadFrase.created_at.desc(), IdentidadFrase.id.desc())
        return list(self.db.scalars(stmt).all())

    def delete_all(self) -> int:
        res = self.db.execute(delete(IdentidadFrase))
        deleted = int(res.rowcount or 0)
        self.db.flush()
        return deleted
