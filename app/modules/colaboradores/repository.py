"""Repository for colaboradores, areas, ciudades, and importaciones."""

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.security import generate_random_token
from app.core.text import normalize_search_text, normalize_whitespace, tokenize_search
from app.modules.catalogos.models import Area, Ciudad
from app.modules.colaboradores.models import Colaborador, Importacion


class ColaboradorRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_public_id(self, public_id: str) -> Colaborador | None:
        stmt = (
            select(Colaborador)
            .options(joinedload(Colaborador.area), joinedload(Colaborador.ciudad))
            .where(Colaborador.public_id == public_id)
        )
        return self.db.scalar(stmt)

    def get_all_by_normalized_name(self) -> dict[str, Colaborador]:
        stmt = select(Colaborador).options(joinedload(Colaborador.area), joinedload(Colaborador.ciudad))
        rows = self.db.scalars(stmt).all()
        return {row.nombre_normalizado: row for row in rows}

    def search_active(
        self,
        query: str,
        limit: int = 10,
        exclude_public_id: str | None = None,
    ) -> list[Colaborador]:
        tokens = tokenize_search(query)
        if not tokens:
            return []

        stmt = (
            select(Colaborador)
            .options(joinedload(Colaborador.area), joinedload(Colaborador.ciudad))
            .where(Colaborador.activo.is_(True))
        )
        if exclude_public_id:
            stmt = stmt.where(Colaborador.public_id != exclude_public_id)

        for tok in tokens:
            stmt = stmt.where(Colaborador.nombre_normalizado.like(f"%{tok}%"))

        candidates = self.db.scalars(stmt.limit(max(limit * 4, 40))).all()
        norm_query = normalize_search_text(query)

        def relevance_key(col: Colaborador) -> tuple[int, int, str]:
            name_norm = col.nombre_normalizado
            starts_full = 0 if name_norm.startswith(norm_query) else 1
            first_token_match = 0 if any(part.startswith(tokens[0]) for part in name_norm.split(" ")) else 1
            return (starts_full, first_token_match, name_norm)

        candidates.sort(key=relevance_key)
        return candidates[:limit]

    def list_admin(
        self,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        activo: bool | None = None,
    ) -> tuple[list[Colaborador], int]:
        stmt = select(Colaborador).options(joinedload(Colaborador.area), joinedload(Colaborador.ciudad))
        count_stmt = select(func.count(Colaborador.id))

        if activo is not None:
            stmt = stmt.where(Colaborador.activo.is_(activo))
            count_stmt = count_stmt.where(Colaborador.activo.is_(activo))

        if search:
            tokens = tokenize_search(search)
            for tok in tokens:
                cond = or_(
                    Colaborador.nombre_normalizado.like(f"%{tok}%"),
                    Colaborador.cargo.ilike(f"%{tok}%"),
                    Colaborador.departamento.ilike(f"%{tok}%"),
                    Colaborador.codigo_empleado.like(f"%{tok}%"),
                )
                stmt = stmt.where(cond)
                count_stmt = count_stmt.where(cond)

        total = self.db.scalar(count_stmt) or 0
        stmt = stmt.order_by(Colaborador.nombre_completo.asc()).offset((page - 1) * page_size).limit(page_size)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def get_or_create_area(self, nombre: str) -> Area:
        clean = normalize_whitespace(nombre)
        norm = normalize_search_text(clean)
        area = self.db.scalar(select(Area).where(Area.nombre_normalizado == norm))
        if area:
            return area
        area = Area(nombre=clean, nombre_normalizado=norm, activo=True)
        self.db.add(area)
        self.db.flush()
        return area

    def get_or_create_ciudad(self, nombre: str) -> Ciudad:
        clean = normalize_whitespace(nombre)
        norm = normalize_search_text(clean)
        ciudad = self.db.scalar(select(Ciudad).where(Ciudad.nombre_normalizado == norm))
        if ciudad:
            return ciudad
        ciudad = Ciudad(nombre=clean, nombre_normalizado=norm, activo=True)
        self.db.add(ciudad)
        self.db.flush()
        return ciudad

    def upsert_colaborador(
        self,
        nombre_completo: str,
        nombre_normalizado: str,
        cargo: str,
        departamento: str,
        area: Area,
        ciudad: Ciudad,
        activo: bool,
        existing: Colaborador | None = None,
    ) -> tuple[Colaborador, str]:
        if existing is None:
            pub_id = generate_random_token(12)
            col = Colaborador(
                public_id=pub_id,
                codigo_empleado=f"EMP-{pub_id[:10].upper()}",
                nombres=nombre_completo,
                apellidos="",
                nombre_completo=nombre_completo,
                nombre_normalizado=nombre_normalizado,
                cargo=cargo,
                departamento=departamento,
                area_id=area.id,
                ciudad_id=ciudad.id,
                activo=activo,
            )
            self.db.add(col)
            return col, "nuevo"

        changed = (
            existing.nombre_completo != nombre_completo
            or existing.cargo != cargo
            or existing.departamento != departamento
            or existing.area_id != area.id
            or existing.ciudad_id != ciudad.id
            or existing.activo != activo
        )
        if not changed:
            return existing, "sin_cambios"

        existing.nombres = nombre_completo
        existing.nombre_completo = nombre_completo
        existing.nombre_normalizado = nombre_normalizado
        existing.cargo = cargo
        existing.departamento = departamento
        existing.area_id = area.id
        existing.ciudad_id = ciudad.id
        existing.activo = activo
        return existing, "actualizado"

    def record_importacion(
        self,
        nombre_archivo: str,
        total_registros: int,
        registros_nuevos: int,
        registros_actualizados: int,
        registros_sin_cambios: int,
        registros_invalidos: int,
        resultado: str,
    ) -> Importacion:
        imp = Importacion(
            nombre_archivo=nombre_archivo,
            total_registros=total_registros,
            registros_nuevos=registros_nuevos,
            registros_actualizados=registros_actualizados,
            registros_sin_cambios=registros_sin_cambios,
            registros_invalidos=registros_invalidos,
            resultado=resultado,
        )
        self.db.add(imp)
        self.db.flush()
        return imp

    def list_importaciones(self, limit: int = 20) -> list[Importacion]:
        stmt = select(Importacion).order_by(Importacion.created_at.desc()).limit(limit)
        return list(self.db.scalars(stmt).all())

    def clear_master(self) -> tuple[int, int]:
        """Delete unreferenced collaborators and deactivate those referenced by postulaciones."""
        from app.modules.postulaciones.models import Postulacion

        postulante_ids = set(self.db.scalars(select(Postulacion.postulante_id).distinct()).all())
        nominado_ids = set(self.db.scalars(select(Postulacion.nominado_id).distinct()).all())
        referenced_ids = postulante_ids | nominado_ids

        if referenced_ids:
            del_stmt = delete(Colaborador).where(Colaborador.id.not_in(referenced_ids))
            deact_stmt = (
                update(Colaborador)
                .where(Colaborador.id.in_(referenced_ids), Colaborador.activo.is_(True))
                .values(activo=False)
            )
            deact_res = self.db.execute(deact_stmt)
            deactivated = int(deact_res.rowcount or 0)
        else:
            del_stmt = delete(Colaborador)
            deactivated = 0

        del_res = self.db.execute(del_stmt)
        deleted = int(del_res.rowcount or 0)
        self.db.flush()
        return deleted, deactivated

    def list_faltantes_participar(
        self,
        area: str | None = None,
        departamento: str | None = None,
        ciudad: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
        paginate: bool = True,
    ) -> tuple[
        list[Colaborador],
        int,
        int,
        int,
        int,
        list[tuple[str, int]],
        list[tuple[str, int]],
    ]:
        """List active collaborators with 0 postulaciones sent (postulante_id)."""
        from app.modules.postulaciones.models import Postulacion

        participated_subq = select(Postulacion.postulante_id).distinct()

        total_activos = self.db.scalar(
            select(func.count(Colaborador.id)).where(Colaborador.activo.is_(True))
        ) or 0
        total_participaron = self.db.scalar(
            select(func.count(Colaborador.id)).where(
                Colaborador.activo.is_(True),
                Colaborador.id.in_(participated_subq),
            )
        ) or 0
        total_faltantes = max(0, total_activos - total_participaron)

        stmt = (
            select(Colaborador)
            .options(joinedload(Colaborador.area), joinedload(Colaborador.ciudad))
            .where(Colaborador.activo.is_(True), Colaborador.id.not_in(participated_subq))
        )
        count_stmt = select(func.count(Colaborador.id)).where(
            Colaborador.activo.is_(True), Colaborador.id.not_in(participated_subq)
        )
        city_stmt = (
            select(Ciudad.nombre, func.count(Colaborador.id))
            .join(Colaborador.ciudad)
            .where(Colaborador.activo.is_(True), Colaborador.id.not_in(participated_subq))
        )
        depto_label = func.coalesce(func.nullif(Colaborador.departamento, ""), "Sin departamento")
        depto_stmt = (
            select(depto_label, func.count(Colaborador.id))
            .where(Colaborador.activo.is_(True), Colaborador.id.not_in(participated_subq))
        )

        filter_conds = []
        if area:
            filter_conds.append(Colaborador.area.has(Area.nombre == area.strip()))
        if departamento:
            filter_conds.append(Colaborador.departamento == departamento.strip())
        if ciudad:
            filter_conds.append(Colaborador.ciudad.has(Ciudad.nombre == ciudad.strip()))
        if search:
            for tok in tokenize_search(search):
                filter_conds.append(
                    or_(
                        Colaborador.nombre_normalizado.like(f"%{tok}%"),
                        Colaborador.cargo.ilike(f"%{tok}%"),
                        Colaborador.departamento.ilike(f"%{tok}%"),
                    )
                )

        for cond in filter_conds:
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
            city_stmt = city_stmt.where(cond)
            depto_stmt = depto_stmt.where(cond)

        total_filtered = self.db.scalar(count_stmt) or 0
        por_ciudad = [
            (r[0], int(r[1]))
            for r in self.db.execute(
                city_stmt.group_by(Ciudad.nombre).order_by(func.count(Colaborador.id).desc(), Ciudad.nombre.asc())
            ).all()
        ]
        por_departamento = [
            (r[0], int(r[1]))
            for r in self.db.execute(
                depto_stmt.group_by(depto_label).order_by(func.count(Colaborador.id).desc(), depto_label.asc())
            ).all()
        ]

        stmt = stmt.order_by(Colaborador.nombre_completo.asc())
        if paginate:
            stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        items = list(self.db.scalars(stmt).all())
        return items, total_filtered, total_activos, total_participaron, total_faltantes, por_ciudad, por_departamento
