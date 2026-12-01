"""Application service for colaboradores and two-phase Excel import."""

from dataclasses import asdict
from pathlib import Path
import time
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError
from app.core.security import generate_random_token
from app.core.text import normalize_search_text
from app.modules.administracion.models import AuditoriaEvento
from app.modules.colaboradores.repository import ColaboradorRepository
from app.modules.colaboradores.schemas import (
    ClearMasterResponse,
    ColaboradorAdminItem,
    ColaboradorListResponse,
    ColaboradorPublicItem,
    FaltantesParticiparResponse,
    FaltantesSeriesItem,
    ImportacionHistoryItem,
    ImportConfirmResponse,
    ImportPreviewRow,
    ImportRowIssue,
    ImportValidationResponse,
)
from app.services.excel_service import (
    ParsedCollaboratorRow,
    build_missing_participants_xlsx,
    parse_and_validate_excel,
)


_STAGED_IMPORTS: dict[str, tuple[Path, str, float]] = {}
_STAGE_TTL_SECONDS = 1800


def _cleanup_expired_staged_imports() -> None:
    now = time.monotonic()
    expired = [tok for tok, (_, _, ts) in _STAGED_IMPORTS.items() if now - ts > _STAGE_TTL_SECONDS]
    for tok in expired:
        path, _, _ = _STAGED_IMPORTS.pop(tok, (None, "", 0.0))
        if path and path.exists():
            path.unlink(missing_ok=True)


class ColaboradorService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ColaboradorRepository(db)
        self.settings = get_settings()

    def search_public(self, query: str, exclude_public_id: str | None = None) -> list[ColaboradorPublicItem]:
        norm = normalize_search_text(query)
        if len(norm) < self.settings.SEARCH_MIN_CHARACTERS:
            return []
        rows = self.repo.search_active(
            query=query,
            limit=self.settings.SEARCH_MAX_RESULTS,
            exclude_public_id=exclude_public_id,
        )
        return [
            ColaboradorPublicItem(
                public_id=col.public_id,
                nombre_completo=col.nombre_completo,
                cargo=col.cargo,
                departamento=col.departamento,
                area=col.area.nombre,
                ciudad=col.ciudad.nombre,
            )
            for col in rows
        ]

    def list_admin(
        self,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        activo: bool | None = None,
    ) -> ColaboradorListResponse:
        items, total = self.repo.list_admin(page=page, page_size=page_size, search=search, activo=activo)
        return ColaboradorListResponse(
            items=[
                ColaboradorAdminItem(
                    id=c.id,
                    public_id=c.public_id,
                    codigo_empleado=c.codigo_empleado,
                    nombre_completo=c.nombre_completo,
                    cargo=c.cargo,
                    area=c.area.nombre,
                    departamento=c.departamento,
                    ciudad=c.ciudad.nombre,
                    activo=c.activo,
                    updated_at=c.updated_at,
                )
                for c in items
            ],
            total=total,
            page=page,
            page_size=page_size,
        )

    def _classify_row(self, row: ParsedCollaboratorRow, existing_map: dict) -> str:
        existing = existing_map.get(row.nombre_normalizado)
        if existing is None:
            return "nuevo"
        area_norm = normalize_search_text(row.area)
        ciudad_norm = normalize_search_text(row.ciudad)
        changed = (
            existing.nombre_completo != row.nombre_completo
            or existing.cargo != row.cargo
            or existing.departamento != row.departamento
            or existing.area.nombre_normalizado != area_norm
            or existing.ciudad.nombre_normalizado != ciudad_norm
            or existing.activo != row.activo
        )
        return "actualizar" if changed else "sin_cambios"

    def validate_import(self, filename: str, file_bytes: bytes) -> ImportValidationResponse:
        _cleanup_expired_staged_imports()
        if not filename.lower().endswith(".xlsx"):
            raise AppError("Solo se permiten archivos en formato .xlsx.")

        parsed = parse_and_validate_excel(file_bytes)
        existing_map = self.repo.get_all_by_normalized_name()

        nuevos = 0
        actualizados = 0
        sin_cambios = 0
        muestra: list[ImportPreviewRow] = []

        for row in parsed.valid_rows:
            accion = self._classify_row(row, existing_map)
            if accion == "nuevo":
                nuevos += 1
            elif accion == "actualizar":
                actualizados += 1
            else:
                sin_cambios += 1

            if len(muestra) < 50:
                muestra.append(
                    ImportPreviewRow(
                        fila=row.fila,
                        nombre_completo=row.nombre_completo,
                        cargo=row.cargo,
                        area=row.area,
                        departamento=row.departamento,
                        ciudad=row.ciudad,
                        estado=row.estado_texto,
                        accion=accion,
                    )
                )

        puede_confirmar = parsed.invalid_count == 0 and parsed.duplicate_count == 0
        import_token = ""
        if puede_confirmar:
            self.settings.ensure_directories()
            import_token = generate_random_token(24)
            temp_path = self.settings.temp_dir / f"import_{import_token}.xlsx"
            temp_path.write_bytes(file_bytes)
            _STAGED_IMPORTS[import_token] = (temp_path, Path(filename).name, time.monotonic())

        return ImportValidationResponse(
            import_token=import_token,
            nombre_archivo=Path(filename).name,
            total_filas=parsed.total_filas,
            registros_nuevos=nuevos,
            registros_actualizados=actualizados,
            registros_sin_cambios=sin_cambios,
            registros_invalidos=parsed.invalid_count,
            registros_duplicados=parsed.duplicate_count,
            puede_confirmar=puede_confirmar,
            errores=[ImportRowIssue(**asdict(issue)) for issue in parsed.issues[:100]],
            muestra_cambios=muestra,
        )

    def confirm_import(self, import_token: str, ip_origen: str = "") -> ImportConfirmResponse:
        _cleanup_expired_staged_imports()
        staged = _STAGED_IMPORTS.pop(import_token, None)
        if not staged:
            raise NotFoundError("La sesión de importación expiró o no es válida. Vuelve a cargar el archivo.")

        temp_path, safe_filename, _ = staged
        try:
            if not temp_path.exists():
                raise NotFoundError("El archivo temporal de importación ya no está disponible.")
            file_bytes = temp_path.read_bytes()
        finally:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)

        parsed = parse_and_validate_excel(file_bytes)
        if parsed.invalid_count > 0 or parsed.duplicate_count > 0:
            raise AppError("El archivo contiene errores o duplicados que impiden la importación.")

        existing_map = self.repo.get_all_by_normalized_name()
        nuevos = 0
        actualizados = 0
        sin_cambios = 0

        try:
            for row in parsed.valid_rows:
                area = self.repo.get_or_create_area(row.area)
                ciudad = self.repo.get_or_create_ciudad(row.ciudad)
                existing = existing_map.get(row.nombre_normalizado)
                col, status_str = self.repo.upsert_colaborador(
                    nombre_completo=row.nombre_completo,
                    nombre_normalizado=row.nombre_normalizado,
                    cargo=row.cargo,
                    departamento=row.departamento,
                    area=area,
                    ciudad=ciudad,
                    activo=row.activo,
                    existing=existing,
                )
                existing_map[row.nombre_normalizado] = col
                if status_str == "nuevo":
                    nuevos += 1
                elif status_str == "actualizado":
                    actualizados += 1
                else:
                    sin_cambios += 1

            imp = self.repo.record_importacion(
                nombre_archivo=safe_filename,
                total_registros=parsed.total_filas,
                registros_nuevos=nuevos,
                registros_actualizados=actualizados,
                registros_sin_cambios=sin_cambios,
                registros_invalidos=0,
                resultado="EXITOSA",
            )
            self.db.add(
                AuditoriaEvento(
                    evento="IMPORTACION_COLABORADORES",
                    detalle=f"Archivo={safe_filename}, nuevos={nuevos}, actualizados={actualizados}, sin_cambios={sin_cambios}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return ImportConfirmResponse(
            importacion_id=imp.id,
            nombre_archivo=imp.nombre_archivo,
            total_registros=imp.total_registros,
            registros_nuevos=imp.registros_nuevos,
            registros_actualizados=imp.registros_actualizados,
            registros_sin_cambios=imp.registros_sin_cambios,
            registros_invalidos=imp.registros_invalidos,
            resultado=imp.resultado,
        )

    def list_importaciones(self) -> list[ImportacionHistoryItem]:
        rows = self.repo.list_importaciones()
        return [
            ImportacionHistoryItem(
                id=r.id,
                nombre_archivo=r.nombre_archivo,
                total_registros=r.total_registros,
                registros_nuevos=r.registros_nuevos,
                registros_actualizados=r.registros_actualizados,
                registros_sin_cambios=r.registros_sin_cambios,
                registros_invalidos=r.registros_invalidos,
                resultado=r.resultado,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def clear_master(self, ip_origen: str = "") -> ClearMasterResponse:
        try:
            deleted, deactivated = self.repo.clear_master()
            self.db.add(
                AuditoriaEvento(
                    evento="LIMPIEZA_MAESTRO_COLABORADORES",
                    detalle=f"eliminados={deleted}, inactivados_con_historial={deactivated}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        if deactivated > 0:
            msg = (
                f"Se eliminaron {deleted} colaboradores sin postulaciones y se inactivaron {deactivated} "
                f"colaboradores con historial de postulaciones para preservar la integridad histórica."
            )
        else:
            msg = f"Se eliminaron {deleted} colaboradores del maestro actual. Ya puedes cargar el nuevo archivo."
        return ClearMasterResponse(deleted=deleted, deactivated=deactivated, message=msg)

    def list_faltantes_participar(
        self,
        area: str | None = None,
        departamento: str | None = None,
        ciudad: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> FaltantesParticiparResponse:
        items, total_filtered, total_activos, total_participaron, total_faltantes, por_ciudad, por_departamento = (
            self.repo.list_faltantes_participar(
                area=area,
                departamento=departamento,
                ciudad=ciudad,
                search=search,
                page=page,
                page_size=page_size,
                paginate=True,
            )
        )
        return FaltantesParticiparResponse(
            items=[
                ColaboradorAdminItem(
                    id=c.id,
                    public_id=c.public_id,
                    codigo_empleado=c.codigo_empleado,
                    nombre_completo=c.nombre_completo,
                    cargo=c.cargo,
                    departamento=c.departamento,
                    area=c.area.nombre if c.area else "",
                    ciudad=c.ciudad.nombre if c.ciudad else "",
                    activo=c.activo,
                    updated_at=c.updated_at,
                )
                for c in items
            ],
            total=total_filtered,
            total_activos=total_activos,
            total_participaron=total_participaron,
            total_faltantes=total_faltantes,
            page=page,
            page_size=page_size,
            por_ciudad=[FaltantesSeriesItem(label=lbl, count=cnt) for lbl, cnt in por_ciudad],
            por_departamento=[FaltantesSeriesItem(label=lbl, count=cnt) for lbl, cnt in por_departamento],
        )

    def export_faltantes_excel(
        self,
        area: str | None = None,
        departamento: str | None = None,
        ciudad: str | None = None,
        search: str | None = None,
    ) -> bytes:
        items, *_ = self.repo.list_faltantes_participar(
            area=area,
            departamento=departamento,
            ciudad=ciudad,
            search=search,
            paginate=False,
        )
        rows = [
            (
                c.nombre_completo,
                c.cargo,
                c.area.nombre if c.area else "",
                c.departamento,
                c.ciudad.nombre if c.ciudad else "",
            )
            for c in items
        ]
        return build_missing_participants_xlsx(rows)
