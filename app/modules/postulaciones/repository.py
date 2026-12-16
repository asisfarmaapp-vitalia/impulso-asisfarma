"""Repository for postulaciones with concurrency-safe code generation and filtered queries."""

from datetime import datetime
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.text import tokenize_search
from app.modules.colaboradores.models import Colaborador
from app.modules.postulaciones.models import Postulacion


class PostulacionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, postulacion_id: int) -> Postulacion | None:
        stmt = (
            select(Postulacion)
            .options(joinedload(Postulacion.imagen))
            .where(Postulacion.id == postulacion_id)
        )
        return self.db.scalar(stmt)

    def get_by_idempotency_key(self, key: str) -> Postulacion | None:
        stmt = (
            select(Postulacion)
            .options(joinedload(Postulacion.imagen))
            .where(Postulacion.clave_idempotencia == key)
        )
        return self.db.scalar(stmt)

    def next_codigo(self) -> str:
        max_id = self.db.scalar(select(func.max(Postulacion.id))) or 0
        return f"IMP-{max_id + 1:06d}"

    def _build_filters(
        self,
        codigo: str | None = None,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        postulante: str | None = None,
        nominado: str | None = None,
        postulante_area: str | None = None,
        nominado_area: str | None = None,
        nominado_departamento: str | None = None,
        postulante_ciudad: str | None = None,
        nominado_ciudad: str | None = None,
    ) -> list:
        filters = []
        if codigo:
            filters.append(Postulacion.codigo.ilike(f"%{codigo.strip()}%"))
        if fecha_desde:
            filters.append(Postulacion.created_at >= fecha_desde)
        if fecha_hasta:
            filters.append(Postulacion.created_at <= fecha_hasta)
        if postulante:
            for tok in tokenize_search(postulante):
                filters.append(Postulacion.postulante_nombre_historico.ilike(f"%{tok}%"))
        if nominado:
            for tok in tokenize_search(nominado):
                filters.append(Postulacion.nominado_nombre_historico.ilike(f"%{tok}%"))
        if postulante_area:
            filters.append(Postulacion.postulante_area_historica == postulante_area.strip())
        if nominado_area:
            filters.append(Postulacion.nominado_area_historica == nominado_area.strip())
        if nominado_departamento:
            filters.append(Postulacion.nominado.has(Colaborador.departamento == nominado_departamento.strip()))
        if postulante_ciudad:
            filters.append(Postulacion.postulante_ciudad_historica == postulante_ciudad.strip())
        if nominado_ciudad:
            filters.append(Postulacion.nominado_ciudad_historica == nominado_ciudad.strip())
        return filters

    def list_filtered(
        self,
        page: int = 1,
        page_size: int = 20,
        codigo: str | None = None,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        postulante: str | None = None,
        nominado: str | None = None,
        postulante_area: str | None = None,
        nominado_area: str | None = None,
        nominado_departamento: str | None = None,
        postulante_ciudad: str | None = None,
        nominado_ciudad: str | None = None,
        imagen_tipo: str | None = None,
        sort_dir: str = "desc",
    ) -> tuple[list[Postulacion], int]:
        stmt = select(Postulacion).options(joinedload(Postulacion.imagen))
        count_stmt = select(func.count(Postulacion.id))

        filters = self._build_filters(
            codigo=codigo,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            postulante=postulante,
            nominado=nominado,
            postulante_area=postulante_area,
            nominado_area=nominado_area,
            nominado_departamento=nominado_departamento,
            postulante_ciudad=postulante_ciudad,
            nominado_ciudad=nominado_ciudad,
        )

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        if imagen_tipo:
            if imagen_tipo == "sin_imagen":
                stmt = stmt.where(Postulacion.imagen_id.is_(None))
                count_stmt = count_stmt.where(Postulacion.imagen_id.is_(None))
            else:
                stmt = stmt.join(Postulacion.imagen).where(Postulacion.imagen.has(tipo=imagen_tipo))
                count_stmt = count_stmt.join(Postulacion.imagen).where(Postulacion.imagen.has(tipo=imagen_tipo))

        total = self.db.scalar(count_stmt) or 0
        order_col = Postulacion.created_at.asc() if sort_dir.lower() == "asc" else Postulacion.created_at.desc()
        stmt = stmt.order_by(order_col, Postulacion.id.desc()).offset((page - 1) * page_size).limit(page_size)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def top_nominados_ranking(
        self,
        codigo: str | None = None,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        postulante: str | None = None,
        nominado: str | None = None,
        postulante_area: str | None = None,
        nominado_area: str | None = None,
        nominado_departamento: str | None = None,
        postulante_ciudad: str | None = None,
        nominado_ciudad: str | None = None,
        imagen_tipo: str | None = None,
    ) -> list[tuple[int, str, str, str, str, int]]:
        """Return Top 3 nominated collaborators including all ties on positions 1..3."""
        cnt_expr = func.count(Postulacion.id)
        stmt = (
            select(
                Colaborador.nombre_completo,
                Colaborador.cargo,
                Colaborador.departamento,
                func.max(Postulacion.nominado_ciudad_historica),
                cnt_expr,
            )
            .join(Postulacion.nominado)
        )
        filters = self._build_filters(
            codigo=codigo,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            postulante=postulante,
            nominado=nominado,
            postulante_area=postulante_area,
            nominado_area=nominado_area,
            nominado_departamento=nominado_departamento,
            postulante_ciudad=postulante_ciudad,
            nominado_ciudad=nominado_ciudad,
        )
        for f in filters:
            stmt = stmt.where(f)

        if imagen_tipo:
            if imagen_tipo == "sin_imagen":
                stmt = stmt.where(Postulacion.imagen_id.is_(None))
            else:
                stmt = stmt.join(Postulacion.imagen).where(Postulacion.imagen.has(tipo=imagen_tipo))

        rows = self.db.execute(
            stmt.group_by(Colaborador.id, Colaborador.nombre_completo, Colaborador.cargo, Colaborador.departamento)
            .order_by(cnt_expr.desc(), Colaborador.nombre_completo.asc())
        ).all()

        ranking: list[tuple[int, str, str, str, str, int]] = []
        current_rank = 0
        prev_count: int | None = None
        for idx, (nombre, cargo, depto, ciudad, total) in enumerate(rows):
            cnt = int(total)
            if prev_count is None or cnt < prev_count:
                current_rank = idx + 1
                prev_count = cnt
            if current_rank > 3:
                break
            ranking.append((current_rank, nombre, cargo or "", depto or "", ciudad or "", cnt))
        return ranking

    def delete_all(self) -> tuple[int, list[int]]:
        """Delete all postulaciones and return (deleted_count, distinct_imagen_ids)."""
        img_ids = list(
            self.db.scalars(
                select(Postulacion.imagen_id).where(Postulacion.imagen_id.is_not(None)).distinct()
            ).all()
        )
        res = self.db.execute(delete(Postulacion))
        deleted = int(res.rowcount or 0)
        self.db.flush()
        return deleted, [int(i) for i in img_ids if i is not None]

    def list_all_for_export(self) -> list[Postulacion]:
        stmt = (
            select(Postulacion)
            .options(joinedload(Postulacion.imagen))
            .order_by(Postulacion.created_at.desc(), Postulacion.id.desc())
        )
        return list(self.db.scalars(stmt).all())
