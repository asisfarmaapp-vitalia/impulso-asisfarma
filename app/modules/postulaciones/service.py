"""Application service for postulaciones: validation, idempotency, transactional integrity, and PDF."""

from datetime import datetime, time, timezone
import json
from pathlib import Path
import re
import shutil
import uuid
import zipfile
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError, StorageFullError
from app.core.security import create_pdf_download_token, verify_pdf_download_token
from app.core.text import normalize_search_text
from app.modules.administracion.models import AuditoriaEvento
from app.modules.colaboradores.repository import ColaboradorRepository
from app.modules.galeria.models import Imagen
from app.modules.galeria.service import resolve_imagen_path
from app.modules.postulaciones.models import Postulacion
from app.modules.postulaciones.repository import PostulacionRepository
from app.modules.postulaciones.schemas import (
    ClearPostulacionesResponse,
    PostulacionAdminDetail,
    PostulacionAdminItem,
    PostulacionCreateResponse,
    PostulacionListResponse,
    TopNominadoItem,
)
from app.services.excel_service import build_postulaciones_excel
from app.services.image_service import process_and_save_personal_photo
from app.services.pdf_service import generate_recognition_card_pdf


def _check_disk_space_available(target_dir: Path) -> None:
    settings = get_settings()
    target_dir.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(target_dir)
    used_percent = (usage.used / usage.total) * 100.0 if usage.total > 0 else 0.0
    if usage.free < 20 * 1024 * 1024 or used_percent >= 98.0:
        raise StorageFullError(
            "El almacenamiento del servidor está lleno. Por favor contacta al administrador."
        )
    if used_percent >= settings.DISK_CRITICAL_PERCENT and usage.free < 50 * 1024 * 1024:
        raise StorageFullError(
            "Espacio en disco insuficiente para almacenar nuevas fotografías."
        )


def _contains_unsafe_markup(text_val: str) -> bool:
    lowered = text_val.lower()
    return "<script" in lowered or "javascript:" in lowered or "<iframe" in lowered


class PostulacionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = PostulacionRepository(db)
        self.col_repo = ColaboradorRepository(db)
        self.settings = get_settings()

    def create_postulacion(
        self,
        postulante_public_id: str,
        nominado_public_id: str,
        historia: str,
        gracias_opcional: str | None,
        real_confirmado: bool,
        consentimiento_comunicacion: bool,
        clave_idempotencia: str,
        galeria_imagen_public_id: str | None = None,
        foto_bytes: bytes | None = None,
    ) -> PostulacionCreateResponse:
        # 1. Check idempotency first
        idem = (clave_idempotencia or "").strip()
        if not idem or len(idem) < 8 or len(idem) > 64:
            raise AppError("Clave de idempotencia inválida.", code="invalid_idempotency")

        existing = self.repo.get_by_idempotency_key(idem)
        if existing:
            return self._to_create_response(existing)

        # 2. Validate inputs
        if not real_confirmado:
            raise AppError("Debes confirmar que tu historia es real y la compartes con respeto.")

        historia_clean = (historia or "").strip()
        if _contains_unsafe_markup(historia_clean):
            raise AppError("El texto contiene contenido no permitido.")
        if len(historia_clean) < self.settings.STORY_MIN_LENGTH:
            raise AppError(
                f"La historia debe tener al menos {self.settings.STORY_MIN_LENGTH} caracteres."
            )
        if len(historia_clean) > self.settings.STORY_MAX_LENGTH:
            raise AppError(
                f"La historia no puede superar los {self.settings.STORY_MAX_LENGTH} caracteres."
            )

        gracias_clean = (gracias_opcional or "").strip() or None
        if gracias_clean:
            if _contains_unsafe_markup(gracias_clean):
                raise AppError("El texto opcional contiene contenido no permitido.")
            if len(gracias_clean) > self.settings.THANKS_MAX_LENGTH:
                raise AppError(
                    f"El mensaje opcional no puede superar {self.settings.THANKS_MAX_LENGTH} caracteres."
                )

        if foto_bytes is not None and galeria_imagen_public_id:
            raise AppError("Solo puedes asociar una imagen por reconocimiento.")

        # 3. Validate collaborators from SQLite (backend is source of truth)
        postulante = self.col_repo.get_by_public_id(postulante_public_id.strip())
        if not postulante:
            raise NotFoundError("No encontramos tu registro en el maestro de colaboradores.")
        if not postulante.activo:
            raise AppError("Tu registro de colaborador se encuentra inactivo. Contacta al administrador.")

        nominado = self.col_repo.get_by_public_id(nominado_public_id.strip())
        if not nominado:
            raise NotFoundError("No encontramos al colaborador nominado en el maestro.")
        if not nominado.activo:
            raise AppError("El colaborador seleccionado no se encuentra activo actualmente.")

        if postulante.id == nominado.id:
            raise AppError("No puedes autonominarte. ¡Piensa en un compañero que te impulse!")

        # 4. Validate or process image BEFORE opening write lock
        selected_gallery_img: Imagen | None = None
        processed_photo = None
        saved_photo_path: Path | None = None

        if galeria_imagen_public_id:
            selected_gallery_img = self.db.scalar(
                select(Imagen).where(
                    Imagen.public_id == galeria_imagen_public_id.strip(),
                    Imagen.activo.is_(True),
                    Imagen.tipo.in_(["avatar", "ilustracion", "gif", "sticker"]),
                )
            )
            if not selected_gallery_img:
                raise AppError("La imagen de galería seleccionada no existe o ya no está disponible.")

        if foto_bytes is not None:
            _check_disk_space_available(self.settings.uploads_dir)
            processed_photo = process_and_save_personal_photo(
                raw_bytes=foto_bytes,
                dest_dir=self.settings.uploads_dir,
            )
            saved_photo_path = self.settings.uploads_dir / processed_photo.filename

        # 5. Atomic DB transaction with compensation on failure
        autorizaciones_json = json.dumps(
            {
                "historia_real_respeto": bool(real_confirmado),
                "autorizacion_comunicacion": bool(consentimiento_comunicacion),
            },
            ensure_ascii=False,
        )

        try:
            # Ensure immediate write lock in SQLite for safe sequential code generation
            if self.db.bind and self.db.bind.dialect.name == "sqlite":
                self.db.execute(text("BEGIN IMMEDIATE"))

            # Re-check idempotency inside write lock
            existing = self.repo.get_by_idempotency_key(idem)
            if existing:
                self.db.rollback()
                if saved_photo_path and saved_photo_path.exists():
                    saved_photo_path.unlink(missing_ok=True)
                return self._to_create_response(existing)

            imagen_id: int | None = None
            if selected_gallery_img is not None:
                imagen_id = selected_gallery_img.id
            elif processed_photo is not None:
                img_rec = Imagen(
                    public_id=processed_photo.public_id,
                    tipo="foto_personal",
                    categoria="Personal",
                    nombre="Fotografía personal",
                    ruta_relativa=processed_photo.ruta_relativa,
                    ruta_fotograma_pdf=None,
                    mime_type=processed_photo.mime_type,
                    tamano_bytes=processed_photo.tamano_bytes,
                    ancho=processed_photo.ancho,
                    alto=processed_photo.alto,
                    hash_sha256=processed_photo.hash_sha256,
                    origen="usuario",
                    licencia="Autorización del colaborador",
                    atribucion="",
                    activo=True,
                )
                self.db.add(img_rec)
                self.db.flush()
                imagen_id = img_rec.id

            codigo = self.repo.next_codigo()
            postulacion = Postulacion(
                codigo=codigo,
                postulante_id=postulante.id,
                nominado_id=nominado.id,
                postulante_nombre_historico=postulante.nombre_completo,
                postulante_area_historica=postulante.area.nombre,
                postulante_ciudad_historica=postulante.ciudad.nombre,
                nominado_nombre_historico=nominado.nombre_completo,
                nominado_area_historica=nominado.area.nombre,
                nominado_ciudad_historica=nominado.ciudad.nombre,
                historia=historia_clean,
                gracias_opcional=gracias_clean,
                imagen_id=imagen_id,
                autorizaciones=autorizaciones_json,
                version_autorizaciones="1.0",
                version_plantilla_pdf="1.0",
                clave_idempotencia=idem,
            )
            self.db.add(postulacion)
            self.db.commit()
            self.db.refresh(postulacion)
        except IntegrityError:
            self.db.rollback()
            if saved_photo_path and saved_photo_path.exists():
                saved_photo_path.unlink(missing_ok=True)
            existing = self.repo.get_by_idempotency_key(idem)
            if existing:
                return self._to_create_response(existing)
            raise AppError("No se pudo registrar la postulación por un conflicto temporal. Intenta de nuevo.")
        except Exception:
            self.db.rollback()
            if saved_photo_path and saved_photo_path.exists():
                saved_photo_path.unlink(missing_ok=True)
            raise

        return self._to_create_response(postulacion)

    def _to_create_response(self, p: Postulacion) -> PostulacionCreateResponse:
        return PostulacionCreateResponse(
            codigo=p.codigo,
            postulante_nombre=p.postulante_nombre_historico,
            postulante_area=p.postulante_area_historica,
            postulante_ciudad=p.postulante_ciudad_historica,
            nominado_nombre=p.nominado_nombre_historico,
            nominado_area=p.nominado_area_historica,
            nominado_ciudad=p.nominado_ciudad_historica,
            historia=p.historia,
            gracias_opcional=p.gracias_opcional,
            imagen_tipo=p.imagen.tipo if p.imagen else None,
            imagen_nombre=p.imagen.nombre if p.imagen else None,
            pdf_token=create_pdf_download_token(p.id),
            created_at=p.created_at,
        )

    def generate_pdf_by_token(self, token: str) -> tuple[str, bytes]:
        pid = verify_pdf_download_token(token)
        if pid is None:
            raise NotFoundError("El enlace de descarga del PDF expiró o no es válido.")
        return self.generate_pdf_by_id(pid)

    def _render_postulacion_pdf(self, p: Postulacion) -> bytes:
        img_path: Path | None = None
        if p.imagen:
            rel_for_pdf = p.imagen.ruta_fotograma_pdf or p.imagen.ruta_relativa
            img_path = resolve_imagen_path(rel_for_pdf)

        created_utc = p.created_at
        if created_utc.tzinfo is None:
            created_utc = created_utc.replace(tzinfo=timezone.utc)
        bogota_dt = created_utc.astimezone(ZoneInfo(self.settings.APP_TIMEZONE))
        fecha_texto = bogota_dt.strftime("%d/%m/%Y")

        return generate_recognition_card_pdf(
            codigo=p.codigo,
            nominado_nombre=p.nominado_nombre_historico,
            nominado_area=p.nominado_area_historica,
            nominado_ciudad=p.nominado_ciudad_historica,
            postulante_nombre=p.postulante_nombre_historico,
            postulante_area=p.postulante_area_historica,
            postulante_ciudad=p.postulante_ciudad_historica,
            historia=p.historia,
            gracias_opcional=p.gracias_opcional,
            imagen_path=img_path,
            fecha_texto=fecha_texto,
        )

    def generate_pdf_by_id(self, postulacion_id: int) -> tuple[str, bytes]:
        p = self.repo.get_by_id(postulacion_id)
        if not p:
            raise NotFoundError("Postulación no encontrada.")
        pdf_bytes = self._render_postulacion_pdf(p)
        filename = f"IMPULSO_{p.codigo}.pdf"
        return filename, pdf_bytes

    def list_admin(
        self,
        page: int = 1,
        page_size: int = 20,
        codigo: str | None = None,
        fecha_desde: str | None = None,
        fecha_hasta: str | None = None,
        postulante: str | None = None,
        nominado: str | None = None,
        postulante_area: str | None = None,
        nominado_area: str | None = None,
        nominado_departamento: str | None = None,
        postulante_ciudad: str | None = None,
        nominado_ciudad: str | None = None,
        imagen_tipo: str | None = None,
        sort_dir: str = "desc",
    ) -> PostulacionListResponse:
        tz = ZoneInfo(self.settings.APP_TIMEZONE)
        dt_desde = None
        dt_hasta = None
        if fecha_desde:
            d = datetime.strptime(fecha_desde.strip(), "%Y-%m-%d").date()
            dt_desde = datetime.combine(d, time.min, tzinfo=tz).astimezone(timezone.utc)
        if fecha_hasta:
            d = datetime.strptime(fecha_hasta.strip(), "%Y-%m-%d").date()
            dt_hasta = datetime.combine(d, time.max, tzinfo=tz).astimezone(timezone.utc)

        items, total = self.repo.list_filtered(
            page=page,
            page_size=page_size,
            codigo=codigo,
            fecha_desde=dt_desde,
            fecha_hasta=dt_hasta,
            postulante=postulante,
            nominado=nominado,
            postulante_area=postulante_area,
            nominado_area=nominado_area,
            nominado_departamento=nominado_departamento,
            postulante_ciudad=postulante_ciudad,
            nominado_ciudad=nominado_ciudad,
            imagen_tipo=imagen_tipo,
            sort_dir=sort_dir,
        )
        ranking_rows = self.repo.top_nominados_ranking(
            codigo=codigo,
            fecha_desde=dt_desde,
            fecha_hasta=dt_hasta,
            postulante=postulante,
            nominado=nominado,
            postulante_area=postulante_area,
            nominado_area=nominado_area,
            nominado_departamento=nominado_departamento,
            postulante_ciudad=postulante_ciudad,
            nominado_ciudad=nominado_ciudad,
            imagen_tipo=imagen_tipo,
        )
        return PostulacionListResponse(
            items=[
                PostulacionAdminItem(
                    id=p.id,
                    codigo=p.codigo,
                    created_at=p.created_at,
                    postulante_nombre=p.postulante_nombre_historico,
                    postulante_area=p.postulante_area_historica,
                    postulante_ciudad=p.postulante_ciudad_historica,
                    nominado_nombre=p.nominado_nombre_historico,
                    nominado_area=p.nominado_area_historica,
                    nominado_ciudad=p.nominado_ciudad_historica,
                    imagen_tipo=p.imagen.tipo if p.imagen else None,
                )
                for p in items
            ],
            total=total,
            page=page,
            page_size=page_size,
            top_ranking=[
                TopNominadoItem(
                    puesto=puesto,
                    nombre_completo=nombre,
                    cargo=cargo,
                    departamento=depto,
                    ciudad=ciudad,
                    total_postulaciones=cnt,
                )
                for puesto, nombre, cargo, depto, ciudad, cnt in ranking_rows
            ],
        )

    def get_admin_detail(self, postulacion_id: int) -> PostulacionAdminDetail:
        p = self.repo.get_by_id(postulacion_id)
        if not p:
            raise NotFoundError("Postulación no encontrada.")
        try:
            auth_dict = json.loads(p.autorizaciones)
        except Exception:
            auth_dict = {}
        return PostulacionAdminDetail(
            id=p.id,
            codigo=p.codigo,
            created_at=p.created_at,
            postulante_nombre=p.postulante_nombre_historico,
            postulante_area=p.postulante_area_historica,
            postulante_ciudad=p.postulante_ciudad_historica,
            nominado_nombre=p.nominado_nombre_historico,
            nominado_area=p.nominado_area_historica,
            nominado_ciudad=p.nominado_ciudad_historica,
            historia=p.historia,
            gracias_opcional=p.gracias_opcional,
            imagen_tipo=p.imagen.tipo if p.imagen else None,
            imagen_nombre=p.imagen.nombre if p.imagen else None,
            imagen_url=f"/api/v1/admin/postulaciones/{p.id}/imagen" if p.imagen else None,
            autorizaciones=auth_dict,
            version_autorizaciones=p.version_autorizaciones,
            version_plantilla_pdf=p.version_plantilla_pdf,
        )

    def get_admin_image_path(self, postulacion_id: int) -> tuple[str, Path]:
        p = self.repo.get_by_id(postulacion_id)
        if not p or not p.imagen:
            raise NotFoundError("Imagen no encontrada para esta postulación.")
        path = resolve_imagen_path(p.imagen.ruta_relativa)
        if not path:
            raise NotFoundError("Archivo de imagen no disponible.")
        return p.imagen.mime_type, path

    def clear_all_postulaciones(self, ip_origen: str = "") -> ClearPostulacionesResponse:
        """Delete all postulaciones and clean up private uploaded personal photos."""
        files_to_delete: list[Path] = []
        photos_deleted = 0
        try:
            deleted, img_ids = self.repo.delete_all()
            if img_ids:
                personal_imgs = list(
                    self.db.scalars(
                        select(Imagen).where(Imagen.id.in_(img_ids), Imagen.tipo == "foto_personal")
                    ).all()
                )
                for img in personal_imgs:
                    p = resolve_imagen_path(img.ruta_relativa)
                    if p:
                        files_to_delete.append(p)
                    self.db.delete(img)
                    photos_deleted += 1

            self.db.add(
                AuditoriaEvento(
                    evento="LIMPIEZA_POSTULACIONES",
                    detalle=f"eliminadas={deleted}, fotos_eliminadas={photos_deleted}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        for fpath in files_to_delete:
            try:
                fpath.unlink(missing_ok=True)
            except Exception:
                pass

        return ClearPostulacionesResponse(
            deleted=deleted,
            photos_deleted=photos_deleted,
            message=f"Se eliminaron {deleted} postulaciones y {photos_deleted} fotografías asociadas.",
        )

    def export_all_excel(self) -> bytes:
        """Export all postulaciones and the Top 3 podium summary to a 2-sheet XLSX file."""
        all_posts = self.repo.list_all_for_export()
        ranking_rows = self.repo.top_nominados_ranking()
        post_rows = [
            (
                p.postulante_nombre_historico,
                p.nominado_nombre_historico,
                p.nominado_area_historica,
                p.nominado_ciudad_historica,
                p.historia,
                p.gracias_opcional or "",
            )
            for p in all_posts
        ]
        return build_postulaciones_excel(post_rows, ranking_rows)

    def export_all_pdfs_zip(self, ip_origen: str = "") -> Path:
        """Generate all recognition card PDFs into a temporary ZIP file on disk."""
        all_posts = self.repo.list_all_for_export()
        if not all_posts:
            raise AppError("No hay postulaciones registradas para descargar.")

        self.settings.ensure_directories()
        _check_disk_space_available(self.settings.temp_dir)
        zip_path = self.settings.temp_dir / f"impulso_pdfs_{uuid.uuid4().hex}.zip"

        try:
            with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
                for p in all_posts:
                    safe_name = re.sub(
                        r"[^A-Z0-9]+",
                        "_",
                        normalize_search_text(p.nominado_nombre_historico).upper(),
                    ).strip("_") or "COLABORADOR"
                    entry_name = f"{p.codigo}_{safe_name[:80]}.pdf"
                    pdf_bytes = self._render_postulacion_pdf(p)
                    zf.writestr(entry_name, pdf_bytes)

            self.db.add(
                AuditoriaEvento(
                    evento="DESCARGA_MASIVA_PDF",
                    detalle=f"total_pdfs={len(all_posts)}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
        except Exception:
            zip_path.unlink(missing_ok=True)
            self.db.rollback()
            raise

        return zip_path
