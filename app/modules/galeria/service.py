"""Service for local gallery management and safe media resolution."""

from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ASSETS_DIR, get_settings
from app.core.exceptions import AppError, NotFoundError
from app.modules.administracion.models import AuditoriaEvento
from app.modules.galeria.models import Imagen
from app.modules.galeria.schemas import (
    GALLERY_CATEGORIES,
    GALLERY_TYPES,
    GaleriaAdminItem,
    GaleriaBulkUploadResponse,
    GaleriaPatchRequest,
    GaleriaPublicItem,
    GaleriaPublicResponse,
    GiphyGifSchema,
    GiphySearchResponse,
)
from app.services.giphy_service import download_giphy_gif, is_allowed_cdn_url, search_giphy_gifs
from app.services.klipy_service import download_klipy_gif, search_klipy_gifs
from app.services.image_service import save_gallery_asset


def resolve_imagen_path(ruta_relativa: str) -> Path | None:
    """Resolve a stored relative image path safely against DATA_DIR or built-in assets."""
    settings = get_settings()
    clean_rel = ruta_relativa.lstrip("/").replace("\\", "/")
    if ".." in Path(clean_rel).parts:
        return None

    data_candidate = (settings.resolved_data_dir / clean_rel).resolve()
    if str(data_candidate).startswith(str(settings.resolved_data_dir.resolve())) and data_candidate.exists():
        return data_candidate

    assets_candidate = (ASSETS_DIR / clean_rel).resolve()
    if str(assets_candidate).startswith(str(ASSETS_DIR.resolve())) and assets_candidate.exists():
        return assets_candidate

    return None


class GaleriaService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def list_public(self, categoria: str | None = None, tipo: str | None = None) -> GaleriaPublicResponse:
        stmt = select(Imagen).where(
            Imagen.activo.is_(True),
            Imagen.tipo.in_(list(GALLERY_TYPES)),
        )
        if categoria:
            stmt = stmt.where(Imagen.categoria == categoria)
        if tipo:
            stmt = stmt.where(Imagen.tipo == tipo)
        stmt = stmt.order_by(Imagen.categoria.asc(), Imagen.nombre.asc())
        rows = self.db.scalars(stmt).all()

        return GaleriaPublicResponse(
            categorias=GALLERY_CATEGORIES,
            items=[
                GaleriaPublicItem(
                    public_id=img.public_id,
                    tipo=img.tipo,
                    categoria=img.categoria,
                    nombre=img.nombre,
                    url=f"/api/v1/galeria/media/{img.public_id}",
                    mime_type=img.mime_type,
                )
                for img in rows
            ],
        )

    def get_public_media(self, public_id: str) -> tuple[Imagen, Path]:
        img = self.db.scalar(
            select(Imagen).where(
                Imagen.public_id == public_id,
                Imagen.tipo.in_(list(GALLERY_TYPES)),
            )
        )
        if not img:
            raise NotFoundError("Recurso de galería no encontrado.")
        path = resolve_imagen_path(img.ruta_relativa)
        if not path:
            raise NotFoundError("Archivo físico de galería no disponible.")
        return img, path

    def list_admin(self) -> list[GaleriaAdminItem]:
        stmt = (
            select(Imagen)
            .where(Imagen.tipo.in_(list(GALLERY_TYPES)))
            .order_by(Imagen.activo.desc(), Imagen.categoria.asc(), Imagen.nombre.asc())
        )
        rows = self.db.scalars(stmt).all()
        return [self._to_admin_item(img) for img in rows]

    def create_admin_asset(
        self,
        raw_bytes: bytes,
        tipo: str,
        categoria: str,
        nombre: str,
        origen: str,
        licencia: str,
        atribucion: str,
        ip_origen: str = "",
    ) -> GaleriaAdminItem:
        if tipo not in GALLERY_TYPES:
            raise AppError(f"Tipo de recurso inválido. Usa uno de: {', '.join(sorted(GALLERY_TYPES))}.")
        if categoria not in GALLERY_CATEGORIES:
            raise AppError("Categoría de galería no válida.")

        subdir_map = {
            "avatar": "avatares",
            "ilustracion": "ilustraciones",
            "sticker": "ilustraciones",
            "gif": "gifs",
        }
        subdir = subdir_map[tipo]
        dest_dir = self.settings.gallery_dir / subdir
        processed = save_gallery_asset(
            raw_bytes=raw_bytes,
            tipo=tipo,
            dest_dir=dest_dir,
            relative_prefix=f"gallery/{subdir}",
        )

        img = Imagen(
            public_id=processed.public_id,
            tipo=tipo,
            categoria=categoria,
            nombre=nombre.strip(),
            ruta_relativa=processed.ruta_relativa,
            ruta_fotograma_pdf=processed.ruta_fotograma_pdf,
            mime_type=processed.mime_type,
            tamano_bytes=processed.tamano_bytes,
            ancho=processed.ancho,
            alto=processed.alto,
            hash_sha256=processed.hash_sha256,
            origen=origen.strip() or "Administrador",
            licencia=licencia.strip() or "Uso corporativo interno",
            atribucion=atribucion.strip(),
            activo=True,
        )
        self.db.add(img)
        self.db.add(
            AuditoriaEvento(
                evento="GALERIA_CREAR",
                detalle=f"Recurso creado: {img.nombre} ({img.tipo}/{img.categoria})",
                ip_origen=ip_origen,
            )
        )
        self.db.commit()
        self.db.refresh(img)
        return self._to_admin_item(img)

    def update_admin_asset(self, img_id: int, payload: GaleriaPatchRequest, ip_origen: str = "") -> GaleriaAdminItem:
        img = self.db.scalar(
            select(Imagen).where(Imagen.id == img_id, Imagen.tipo.in_(list(GALLERY_TYPES)))
        )
        if not img:
            raise NotFoundError("Recurso de galería no encontrado.")

        if payload.activo is not None:
            img.activo = payload.activo
        if payload.categoria is not None:
            if payload.categoria not in GALLERY_CATEGORIES:
                raise AppError("Categoría de galería no válida.")
            img.categoria = payload.categoria
        if payload.nombre is not None:
            img.nombre = payload.nombre.strip()

        self.db.add(
            AuditoriaEvento(
                evento="GALERIA_ACTUALIZAR",
                detalle=f"Recurso id={img.id} actualizado (activo={img.activo})",
                ip_origen=ip_origen,
            )
        )
        self.db.commit()
        self.db.refresh(img)
        return self._to_admin_item(img)

    @staticmethod
    def _to_admin_item(img: Imagen) -> GaleriaAdminItem:
        return GaleriaAdminItem(
            id=img.id,
            public_id=img.public_id,
            tipo=img.tipo,
            categoria=img.categoria,
            nombre=img.nombre,
            url=f"/api/v1/galeria/media/{img.public_id}",
            mime_type=img.mime_type,
            tamano_bytes=img.tamano_bytes,
            ancho=img.ancho,
            alto=img.alto,
            origen=img.origen,
            licencia=img.licencia,
            atribucion=img.atribucion,
            activo=img.activo,
            created_at=img.created_at,
        )

    def search_giphy(self, query: str = "", limit: int = 12) -> GiphySearchResponse:
        klipy_key = (self.settings.KLIPY_API_KEY or "").strip()
        if klipy_key:
            items = search_klipy_gifs(api_key=klipy_key, query=query, limit=limit)
            provider = "KLIPY"
        else:
            giphy_key = (self.settings.GIPHY_API_KEY or "").strip()
            if not giphy_key:
                return GiphySearchResponse(enabled=False, provider="", items=[])
            items = search_giphy_gifs(api_key=giphy_key, query=query, limit=limit)
            provider = "GIPHY"

        return GiphySearchResponse(
            enabled=True,
            provider=provider,
            items=[
                GiphyGifSchema(
                    id=it.id,
                    title=it.title,
                    preview_url=it.preview_url,
                    download_url=it.download_url,
                )
                for it in items
            ],
        )

    def select_giphy_gif(self, giphy_id: str, title: str, url: str) -> GaleriaPublicItem:
        klipy_key = (self.settings.KLIPY_API_KEY or "").strip()
        giphy_key = (self.settings.GIPHY_API_KEY or "").strip()
        if not klipy_key and not giphy_key:
            raise AppError("La integración de búsqueda de GIFs no está configurada.")

        clean_gid = giphy_id.strip()
        if is_allowed_cdn_url(url, ("klipy.com",)):
            if not klipy_key:
                raise AppError("La integración con KLIPY no está configurada.")
            provider = "KLIPY"
            licencia = "KLIPY API"
            atrib_key = f"klipy:{clean_gid}"
            downloader = download_klipy_gif
        elif is_allowed_cdn_url(url, ("giphy.com",)):
            if not giphy_key:
                raise AppError("La integración con GIPHY no está configurada.")
            provider = "GIPHY"
            licencia = "GIPHY API"
            atrib_key = f"giphy:{clean_gid}"
            downloader = download_giphy_gif
        else:
            raise AppError("La URL del GIF no pertenece a un proveedor permitido.")

        existing = self.db.scalar(
            select(Imagen).where(
                Imagen.tipo == "gif",
                Imagen.origen == provider,
                Imagen.atribucion == atrib_key,
            )
        )
        if existing and resolve_imagen_path(existing.ruta_relativa):
            if not existing.activo:
                existing.activo = True
                self.db.commit()
            return GaleriaPublicItem(
                public_id=existing.public_id,
                tipo=existing.tipo,
                categoria=existing.categoria,
                nombre=existing.nombre,
                url=f"/api/v1/galeria/media/{existing.public_id}",
                mime_type=existing.mime_type,
            )

        raw_bytes = downloader(url=url, max_bytes=self.settings.max_upload_bytes)
        dest_dir = self.settings.gallery_dir / "gifs"
        processed = save_gallery_asset(
            raw_bytes=raw_bytes,
            tipo="gif",
            dest_dir=dest_dir,
            relative_prefix="gallery/gifs",
        )
        img = Imagen(
            public_id=processed.public_id,
            tipo="gif",
            categoria="Celebración",
            nombre=(title or f"GIF de {provider}").strip()[:120] or f"GIF de {provider}",
            ruta_relativa=processed.ruta_relativa,
            ruta_fotograma_pdf=processed.ruta_fotograma_pdf,
            mime_type=processed.mime_type,
            tamano_bytes=processed.tamano_bytes,
            ancho=processed.ancho,
            alto=processed.alto,
            hash_sha256=processed.hash_sha256,
            origen=provider,
            licencia=licencia,
            atribucion=atrib_key,
            activo=True,
        )
        self.db.add(img)
        self.db.commit()
        self.db.refresh(img)
        return GaleriaPublicItem(
            public_id=img.public_id,
            tipo=img.tipo,
            categoria=img.categoria,
            nombre=img.nombre,
            url=f"/api/v1/galeria/media/{img.public_id}",
            mime_type=img.mime_type,
        )

    def create_admin_assets_bulk(
        self,
        files: list[tuple[str, bytes]],
        tipo: str,
        categoria: str,
        origen: str,
        licencia: str,
        ip_origen: str = "",
    ) -> GaleriaBulkUploadResponse:
        if tipo not in GALLERY_TYPES:
            raise AppError(f"Tipo de recurso inválido. Usa uno de: {', '.join(sorted(GALLERY_TYPES))}.")
        if categoria not in GALLERY_CATEGORIES:
            raise AppError("Categoría de galería no válida.")
        if not files:
            raise AppError("Debes seleccionar al menos un archivo para subir.")

        subdir_map = {
            "avatar": "avatares",
            "ilustracion": "ilustraciones",
            "sticker": "ilustraciones",
            "gif": "gifs",
        }
        subdir = subdir_map[tipo]
        dest_dir = self.settings.gallery_dir / subdir

        created_imgs: list[Imagen] = []
        failed: list[str] = []
        for filename, raw_bytes in files:
            clean_name = Path(filename or "avatar").stem.replace("_", " ").replace("-", " ").strip()[:120] or "Avatar"
            try:
                if len(raw_bytes) > self.settings.max_upload_bytes:
                    raise AppError(f"excede {self.settings.MAX_UPLOAD_MB} MB")
                processed = save_gallery_asset(
                    raw_bytes=raw_bytes,
                    tipo=tipo,
                    dest_dir=dest_dir,
                    relative_prefix=f"gallery/{subdir}",
                )
                img = Imagen(
                    public_id=processed.public_id,
                    tipo=tipo,
                    categoria=categoria,
                    nombre=clean_name,
                    ruta_relativa=processed.ruta_relativa,
                    ruta_fotograma_pdf=processed.ruta_fotograma_pdf,
                    mime_type=processed.mime_type,
                    tamano_bytes=processed.tamano_bytes,
                    ancho=processed.ancho,
                    alto=processed.alto,
                    hash_sha256=processed.hash_sha256,
                    origen=origen.strip() or "Propia Asisfarma",
                    licencia=licencia.strip() or "Uso corporativo interno",
                    atribucion="",
                    activo=True,
                )
                self.db.add(img)
                created_imgs.append(img)
            except Exception as exc:
                failed.append(f"{filename}: {exc}")

        if created_imgs:
            self.db.add(
                AuditoriaEvento(
                    evento="GALERIA_CARGA_MASIVA",
                    detalle=f"Cargados={len(created_imgs)}, fallidos={len(failed)} ({tipo}/{categoria})",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
            for img in created_imgs:
                self.db.refresh(img)

        msg = f"Se subieron {len(created_imgs)} recursos correctamente."
        if failed:
            msg += f" {len(failed)} archivos no se pudieron procesar."
        return GaleriaBulkUploadResponse(
            uploaded=len(created_imgs),
            failed=failed,
            items=[self._to_admin_item(img) for img in created_imgs],
            message=msg,
        )
