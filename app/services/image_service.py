"""Image validation, EXIF normalization, optimization, and GIF frame extraction using Pillow."""

from dataclasses import dataclass
import hashlib
from io import BytesIO
from pathlib import Path
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.exceptions import AppError


# Prevent decompression bombs (max ~25 megapixels)
Image.MAX_IMAGE_PIXELS = 25_000_000

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
GIF87_MAGIC = b"GIF87a"
GIF89_MAGIC = b"GIF89a"


@dataclass
class ProcessedImageResult:
    public_id: str
    filename: str
    ruta_relativa: str
    ruta_fotograma_pdf: str | None
    mime_type: str
    tamano_bytes: int
    ancho: int
    alto: int
    hash_sha256: str


def _detect_magic_mime(raw_bytes: bytes, allow_gif: bool = False) -> str:
    if raw_bytes.startswith(JPEG_MAGIC):
        return "image/jpeg"
    if raw_bytes.startswith(PNG_MAGIC):
        return "image/png"
    if allow_gif and (raw_bytes.startswith(GIF87_MAGIC) or raw_bytes.startswith(GIF89_MAGIC)):
        return "image/gif"
    raise AppError("El formato del archivo no es compatible. Usa JPG o PNG." if not allow_gif else "Formato de imagen no válido.")


def process_and_save_personal_photo(raw_bytes: bytes, dest_dir: Path, relative_prefix: str = "uploads/postulaciones") -> ProcessedImageResult:
    """Validate, EXIF-correct, strip metadata, optimize (250-500KB target), and save with UUID filename."""
    settings = get_settings()
    if len(raw_bytes) == 0:
        raise AppError("El archivo de imagen está vacío.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise AppError(f"La imagen supera el tamaño máximo permitido de {settings.MAX_UPLOAD_MB} MB.")

    detected_mime = _detect_magic_mime(raw_bytes, allow_gif=False)

    try:
        with Image.open(BytesIO(raw_bytes)) as probe:
            probe.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            width, height = img.size
            if width < 32 or height < 32:
                raise AppError("La imagen es demasiado pequeña (mínimo 32x32 píxeles).")
            if width > 10000 or height > 10000:
                raise AppError("Las dimensiones de la imagen exceden el límite permitido.")

            max_side = 1600
            if max(width, height) > max_side:
                img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                width, height = img.size

            has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
            target_bytes = settings.IMAGE_TARGET_KB * 1024

            out_buf = BytesIO()
            if detected_mime == "image/png" and has_alpha:
                clean_img = img.convert("RGBA")
                clean_img.save(out_buf, format="PNG", optimize=True)
                out_mime = "image/png"
                ext = ".png"
                if out_buf.tell() > target_bytes and max(width, height) > 1000:
                    clean_img.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
                    width, height = clean_img.size
                    out_buf = BytesIO()
                    clean_img.save(out_buf, format="PNG", optimize=True)
            else:
                clean_img = img.convert("RGB")
                out_mime = "image/jpeg"
                ext = ".jpg"
                for quality in (88, 82, 76, 70, 64):
                    out_buf = BytesIO()
                    clean_img.save(out_buf, format="JPEG", quality=quality, optimize=True, progressive=True)
                    if out_buf.tell() <= target_bytes:
                        break
    except AppError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise AppError("No se pudo procesar la imagen. Verifica que el archivo no esté dañado.") from exc

    final_bytes = out_buf.getvalue()
    sha256 = hashlib.sha256(final_bytes).hexdigest()
    public_id = uuid.uuid4().hex
    filename = f"{public_id}{ext}"

    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_dir / f".tmp_{filename}"
    final_path = dest_dir / filename
    try:
        tmp_path.write_bytes(final_bytes)
        tmp_path.replace(final_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return ProcessedImageResult(
        public_id=public_id,
        filename=filename,
        ruta_relativa=f"{relative_prefix}/{filename}",
        ruta_fotograma_pdf=None,
        mime_type=out_mime,
        tamano_bytes=len(final_bytes),
        ancho=width,
        alto=height,
        hash_sha256=sha256,
    )


def save_gallery_asset(
    raw_bytes: bytes,
    tipo: str,
    dest_dir: Path,
    relative_prefix: str,
) -> ProcessedImageResult:
    """Validate and store a gallery image (PNG/JPG/GIF), extracting a static PNG frame for GIFs."""
    settings = get_settings()
    if len(raw_bytes) == 0:
        raise AppError("El archivo está vacío.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise AppError(f"El archivo excede {settings.MAX_UPLOAD_MB} MB.")

    detected_mime = _detect_magic_mime(raw_bytes, allow_gif=True)
    ext_map = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif"}
    ext = ext_map[detected_mime]

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width < 16 or height < 16:
                raise AppError("Dimensiones de imagen demasiado pequeñas.")
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            public_id = uuid.uuid4().hex
            filename = f"{public_id}{ext}"

            dest_dir.mkdir(parents=True, exist_ok=True)
            final_path = dest_dir / filename
            final_path.write_bytes(raw_bytes)

            fotograma_rel = None
            if detected_mime == "image/gif":
                img.seek(0)
                frame = img.convert("RGBA")
                frame_name = f"{public_id}_frame.png"
                frame_path = dest_dir / frame_name
                frame.save(frame_path, format="PNG", optimize=True)
                fotograma_rel = f"{relative_prefix}/{frame_name}"

            return ProcessedImageResult(
                public_id=public_id,
                filename=filename,
                ruta_relativa=f"{relative_prefix}/{filename}",
                ruta_fotograma_pdf=fotograma_rel,
                mime_type=detected_mime,
                tamano_bytes=len(raw_bytes),
                ancho=width,
                alto=height,
                hash_sha256=sha256,
            )
    except AppError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise AppError("No se pudo leer el archivo de imagen de galería.") from exc
