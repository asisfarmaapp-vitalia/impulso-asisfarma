"""Application service for Identidad AsisFarma."""

from datetime import timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError
from app.modules.administracion.models import AuditoriaEvento
from app.modules.colaboradores.repository import ColaboradorRepository
from app.modules.identidad.models import IdentidadFrase
from app.modules.identidad.repository import IdentidadRepository
from app.modules.identidad.schemas import (
    ClearIdentidadResponse,
    IdentidadAdminItem,
    IdentidadCheckResponse,
    IdentidadCreateResponse,
    IdentidadListResponse,
)
from app.services.excel_service import build_identidad_excel


FRASE_MIN_LENGTH = 1
FRASE_MAX_LENGTH = 20
INSPIRACION_MIN_LENGTH = 10
INSPIRACION_MAX_LENGTH = 500


def _contains_unsafe_markup(text_val: str) -> bool:
    lowered = text_val.lower()
    return "<script" in lowered or "javascript:" in lowered or "<iframe" in lowered


class IdentidadService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = IdentidadRepository(db)
        self.col_repo = ColaboradorRepository(db)
        self.settings = get_settings()

    def check_colaborador_participacion(self, public_id: str) -> IdentidadCheckResponse:
        col = self.col_repo.get_by_public_id(public_id.strip())
        if not col:
            raise NotFoundError("No encontramos tu registro en el maestro de colaboradores.")
        if not col.activo:
            raise AppError("Tu registro de colaborador se encuentra inactivo. Contacta al administrador.")

        existing = self.repo.get_by_colaborador_id(col.id)
        if existing:
            return IdentidadCheckResponse(
                ya_participo=True,
                mensaje="Ya registraste tu frase en Identidad AsisFarma. Solo se permite una participación por colaborador y no es posible editarla.",
            )
        return IdentidadCheckResponse(ya_participo=False, mensaje="")

    def create_frase(
        self,
        colaborador_public_id: str,
        frase: str,
        inspiracion: str,
        clave_idempotencia: str,
    ) -> IdentidadCreateResponse:
        idem = (clave_idempotencia or "").strip()
        if not idem or len(idem) < 8 or len(idem) > 64:
            raise AppError("Clave de idempotencia inválida.", code="invalid_idempotency")

        existing_idem = self.repo.get_by_idempotency_key(idem)
        if existing_idem:
            return self._to_create_response(existing_idem)

        frase_clean = " ".join((frase or "").strip().split())
        if _contains_unsafe_markup(frase_clean):
            raise AppError("La frase contiene contenido no permitido.")
        if len(frase_clean) < FRASE_MIN_LENGTH:
            raise AppError(f"La consigna debe tener al menos {FRASE_MIN_LENGTH} caracteres.")
        if len(frase_clean) > FRASE_MAX_LENGTH:
            raise AppError(f"La consigna no puede superar los {FRASE_MAX_LENGTH} caracteres.")

        insp_clean = " ".join((inspiracion or "").strip().split())
        if _contains_unsafe_markup(insp_clean):
            raise AppError("El texto de inspiración contiene contenido no permitido.")
        if len(insp_clean) < INSPIRACION_MIN_LENGTH:
            raise AppError(f"La explicación debe tener al menos {INSPIRACION_MIN_LENGTH} caracteres.")
        if len(insp_clean) > INSPIRACION_MAX_LENGTH:
            raise AppError(f"La explicación no puede superar los {INSPIRACION_MAX_LENGTH} caracteres.")

        col = self.col_repo.get_by_public_id(colaborador_public_id.strip())
        if not col:
            raise NotFoundError("No encontramos tu registro en el maestro de colaboradores.")
        if not col.activo:
            raise AppError("Tu registro de colaborador se encuentra inactivo. Contacta al administrador.")

        if self.repo.get_by_colaborador_id(col.id):
            raise AppError(
                "Ya registraste tu frase en Identidad AsisFarma. Solo se permite una participación por colaborador."
            )

        record = None
        for _ in range(5):
            codigo = self.repo.next_codigo()
            record = IdentidadFrase(
                codigo=codigo,
                colaborador_id=col.id,
                colaborador_nombre_historico=col.nombre_completo,
                colaborador_cargo_historico=col.cargo,
                colaborador_area_historica=col.area.nombre if col.area else "",
                colaborador_departamento_historico=col.departamento,
                colaborador_ciudad_historica=col.ciudad.nombre if col.ciudad else "",
                frase=frase_clean,
                inspiracion=insp_clean,
                clave_idempotencia=idem,
            )
            try:
                self.db.add(record)
                self.db.commit()
                self.db.refresh(record)
                break
            except IntegrityError:
                self.db.rollback()
                again_idem = self.repo.get_by_idempotency_key(idem)
                if again_idem:
                    return self._to_create_response(again_idem)
                if self.repo.get_by_colaborador_id(col.id):
                    raise AppError(
                        "Ya registraste tu frase en Identidad AsisFarma. Solo se permite una participación por colaborador."
                    )
                record = None

        if record is None:
            raise AppError("No se pudo registrar tu frase en este momento. Intenta de nuevo.")

        return self._to_create_response(record)

    @staticmethod
    def _to_create_response(r: IdentidadFrase) -> IdentidadCreateResponse:
        return IdentidadCreateResponse(
            codigo=r.codigo,
            colaborador_nombre=r.colaborador_nombre_historico,
            colaborador_area=r.colaborador_area_historica,
            colaborador_ciudad=r.colaborador_ciudad_historica,
            frase=r.frase,
            inspiracion=r.inspiracion,
            created_at=r.created_at,
        )

    def list_admin(
        self,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        departamento: str | None = None,
        ciudad: str | None = None,
    ) -> IdentidadListResponse:
        items, total = self.repo.list_filtered(
            page=page,
            page_size=page_size,
            search=search,
            departamento=departamento,
            ciudad=ciudad,
        )
        return IdentidadListResponse(
            items=[
                IdentidadAdminItem(
                    id=r.id,
                    codigo=r.codigo,
                    created_at=r.created_at,
                    colaborador_nombre=r.colaborador_nombre_historico,
                    colaborador_cargo=r.colaborador_cargo_historico,
                    colaborador_area=r.colaborador_area_historica,
                    colaborador_departamento=r.colaborador_departamento_historico,
                    colaborador_ciudad=r.colaborador_ciudad_historica,
                    frase=r.frase,
                    inspiracion=r.inspiracion,
                )
                for r in items
            ],
            total=total,
            page=page,
            page_size=page_size,
        )

    def export_excel(self) -> bytes:
        tz = ZoneInfo(self.settings.APP_TIMEZONE)
        rows_db = self.repo.list_all_for_export()
        excel_rows = []
        for r in rows_db:
            dt = r.created_at
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            fecha_str = dt.astimezone(tz).strftime("%Y-%m-%d %H:%M")
            excel_rows.append(
                (
                    r.codigo,
                    fecha_str,
                    r.colaborador_nombre_historico,
                    r.colaborador_cargo_historico,
                    r.colaborador_area_historica,
                    r.colaborador_departamento_historico,
                    r.colaborador_ciudad_historica,
                    r.frase,
                    r.inspiracion,
                )
            )
        return build_identidad_excel(excel_rows)

    def clear_all(self, ip_origen: str = "") -> ClearIdentidadResponse:
        try:
            deleted = self.repo.delete_all()
            self.db.add(
                AuditoriaEvento(
                    evento="LIMPIEZA_IDENTIDAD_ASISFARMA",
                    detalle=f"eliminadas={deleted}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return ClearIdentidadResponse(
            deleted=deleted,
            message=f"Se eliminaron {deleted} frases registradas en Identidad AsisFarma.",
        )
