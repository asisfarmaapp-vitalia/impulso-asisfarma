"""Generate built-in local gallery assets (own corporate graphics) and seed DB idempotently."""

import hashlib
from pathlib import Path
import uuid

from PIL import Image, ImageDraw
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import ASSETS_DIR
from app.modules.galeria.models import Imagen
from app.modules.galeria.schemas import GALLERY_TYPES


GALLERY_ASSETS_DIR = ASSETS_DIR / "gallery"

ITEMS_SPEC = [
    # Avatares
    ("avatar", "Avatares", "Avatar Impulso Azul", "avatares/avatar_azul.png", "#00549F", "#00AFD9"),
    ("avatar", "Avatares", "Avatar Impulso Cian", "avatares/avatar_cian.png", "#00AFD9", "#00549F"),
    ("avatar", "Avatares", "Avatar Impulso Turquesa", "avatares/avatar_turquesa.png", "#007FA3", "#F1FAFD"),
    ("avatar", "Avatares", "Avatar Impulso Dorado", "avatares/avatar_dorado.png", "#D98200", "#00549F"),
    # Ilustraciones (todas las categorías temáticas)
    ("ilustracion", "Agradecimiento", "Corazón de Gratitud", "ilustraciones/agradecimiento.png", "#00549F", "#00AFD9"),
    ("ilustracion", "Trabajo en equipo", "Fuerza en Equipo", "ilustraciones/trabajo_equipo.png", "#007FA3", "#00AFD9"),
    ("ilustracion", "Compañerismo", "Puente de Compañerismo", "ilustraciones/companerismo.png", "#00AFD9", "#00549F"),
    ("ilustracion", "Liderazgo", "Faro de Liderazgo", "ilustraciones/liderazgo.png", "#00549F", "#F2A900"),
    ("ilustracion", "Celebración", "Estrella de Celebración", "ilustraciones/celebracion.png", "#00AFD9", "#F2A900"),
    ("ilustracion", "Admiración", "Insignia de Admiración", "ilustraciones/admiracion.png", "#00549F", "#26BFE6"),
    ("ilustracion", "Solidaridad", "Manos Solidarias", "ilustraciones/solidaridad.png", "#007FA3", "#26BFE6"),
    ("ilustracion", "Compromiso", "Meta Compartida", "ilustraciones/compromiso.png", "#00549F", "#007FA3"),
    ("ilustracion", "Inspiración", "Chispa de Inspiración", "ilustraciones/inspiracion.png", "#00AFD9", "#00549F"),
    # GIFs animados propios
    ("gif", "Celebración", "Destellos de Celebración", "gifs/celebracion.gif", "#00AFD9", "#F2A900"),
    ("gif", "Agradecimiento", "Latido de Gratitud", "gifs/gratitud.gif", "#00549F", "#00AFD9"),
    ("gif", "Inspiración", "Impulso en Movimiento", "gifs/impulso.gif", "#007FA3", "#26BFE6"),
]


def _draw_avatar(path: Path, c1: str, c2: str) -> None:
    size = 512
    img = Image.new("RGBA", (size, size), (241, 250, 253, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((24, 24, size - 24, size - 24), fill=c1)
    draw.ellipse((176, 112, 336, 272), fill="#FFFFFF")
    draw.pieslice((106, 288, 406, 530), start=180, end=360, fill="#FFFFFF")
    draw.ellipse((24, 24, size - 24, size - 24), outline=c2, width=12)
    img.thumbnail((256, 256), Image.Resampling.LANCZOS)
    img.save(path, format="PNG", optimize=True)


def _draw_illustration(path: Path, categoria: str, c1: str, c2: str) -> None:
    w, h = 640, 440
    img = Image.new("RGBA", (w, h), "#F1FAFD")
    draw = ImageDraw.Draw(img)
    # Soft geometric background
    draw.rounded_rectangle((16, 16, w - 16, h - 16), radius=36, fill="#FFFFFF", outline="#CFE3EE", width=4)
    draw.ellipse((60, 50, 260, 250), fill="#E6F7FC")
    draw.ellipse((380, 170, 580, 370), fill="#EBF3FA")

    cx, cy = w // 2, h // 2
    if categoria in ("Agradecimiento", "Solidaridad"):
        # Heart / emblem
        draw.ellipse((cx - 85, cy - 75, cx + 5, cy + 15), fill=c1)
        draw.ellipse((cx - 5, cy - 75, cx + 85, cy + 15), fill=c1)
        draw.polygon([(cx - 82, cy - 15), (cx + 82, cy - 15), (cx, cy + 85)], fill=c1)
        draw.ellipse((cx - 24, cy - 42, cx + 24, cy + 6), fill=c2)
    elif categoria in ("Trabajo en equipo", "Compañerismo"):
        # Interlocking circles
        draw.ellipse((cx - 105, cy - 60, cx + 15, cy + 60), fill=c1)
        draw.ellipse((cx - 15, cy - 60, cx + 105, cy + 60), fill=c2)
        draw.ellipse((cx - 45, cy - 20, cx + 45, cy + 70), fill="#FFFFFF", outline=c1, width=6)
    elif categoria in ("Celebración", "Inspiración", "Liderazgo"):
        # Starburst / rays
        draw.ellipse((cx - 78, cy - 78, cx + 78, cy + 78), fill=c2)
        draw.ellipse((cx - 52, cy - 52, cx + 52, cy + 52), fill=c1)
        draw.polygon([(cx, cy - 110), (cx + 24, cy - 24), (cx + 110, cy), (cx + 24, cy + 24),
                      (cx, cy + 110), (cx - 24, cy + 24), (cx - 110, cy), (cx - 24, cy - 24)], fill="#FFFFFF")
    else:
        # Trophy / target
        draw.ellipse((cx - 90, cy - 90, cx + 90, cy + 90), fill=c1)
        draw.ellipse((cx - 58, cy - 58, cx + 58, cy + 58), fill="#FFFFFF")
        draw.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=c2)

    img.thumbnail((320, 220), Image.Resampling.LANCZOS)
    img.save(path, format="PNG", optimize=True)


def _draw_gif(path: Path, frame_path: Path, c1: str, c2: str) -> None:
    w, h = 320, 220
    frames: list[Image.Image] = []
    cx, cy = w // 2, h // 2
    for step in range(8):
        im = Image.new("RGB", (w, h), "#F1FAFD")
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((10, 10, w - 10, h - 10), radius=20, fill="#FFFFFF", outline="#CFE3EE", width=3)
        r = 36 + abs(step - 4) * 6
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c1)
        r2 = 18 + (step % 4) * 4
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=c2)
        # Orbiting sparkles
        for angle_idx in range(4):
            dx = int(75 * ((angle_idx % 2) * 2 - 1) * (0.7 + 0.1 * ((step + angle_idx) % 3)))
            dy = int(45 * ((angle_idx // 2) * 2 - 1))
            d.ellipse((cx + dx - 8, cy + dy - 8, cx + dx + 8, cy + dy + 8), fill=c2 if step % 2 == 0 else c1)
        frames.append(im)

    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=160,
        loop=0,
        optimize=True,
    )
    frames[0].save(frame_path, format="PNG", optimize=True)


def ensure_builtin_gallery_files() -> None:
    for sub in ("avatares", "ilustraciones", "gifs"):
        (GALLERY_ASSETS_DIR / sub).mkdir(parents=True, exist_ok=True)

    for tipo, cat, _, rel, c1, c2 in ITEMS_SPEC:
        target = GALLERY_ASSETS_DIR / rel
        if tipo == "avatar" and not target.exists():
            _draw_avatar(target, c1, c2)
        elif tipo == "ilustracion" and not target.exists():
            _draw_illustration(target, cat, c1, c2)
        elif tipo == "gif":
            frame_target = target.with_name(f"{target.stem}_frame.png")
            if not target.exists() or not frame_target.exists():
                _draw_gif(target, frame_target, c1, c2)

    lic_path = GALLERY_ASSETS_DIR / "LICENCIAS.md"
    if not lic_path.exists():
        lines = [
            "# Licencias de Recursos de Galería Local - IMPULSO Asisfarma\n",
            "| Recurso | Tipo | Categoría | Autor | Fuente | Licencia | Atribución |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for tipo, cat, nombre, rel, _, _ in ITEMS_SPEC:
            lines.append(
                f"| `{rel}` ({nombre}) | {tipo} | {cat} | Asisfarma IMPULSO | Generación local interna | Uso corporativo interno (Propia) | No requerida |"
            )
        lic_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def seed_initial_gallery(db: Session) -> None:
    """Populate initial local gallery records if none exist yet."""
    ensure_builtin_gallery_files()
    count = db.scalar(select(func.count(Imagen.id)).where(Imagen.tipo.in_(list(GALLERY_TYPES)))) or 0
    if count > 0:
        return

    for tipo, cat, nombre, rel, _, _ in ITEMS_SPEC:
        file_path = GALLERY_ASSETS_DIR / rel
        raw_bytes = file_path.read_bytes()
        with Image.open(file_path) as im:
            w, h = im.size
        mime = "image/gif" if rel.endswith(".gif") else "image/png"
        frame_rel = f"gallery/{Path(rel).with_name(Path(rel).stem + '_frame.png').as_posix()}" if rel.endswith(".gif") else None

        db.add(
            Imagen(
                public_id=uuid.uuid4().hex,
                tipo=tipo,
                categoria=cat,
                nombre=nombre,
                ruta_relativa=f"gallery/{rel}",
                ruta_fotograma_pdf=frame_rel,
                mime_type=mime,
                tamano_bytes=len(raw_bytes),
                ancho=w,
                alto=h,
                hash_sha256=hashlib.sha256(raw_bytes).hexdigest(),
                origen="Recursos corporativos locales",
                licencia="Propia - Uso corporativo interno",
                atribucion="",
                activo=True,
            )
        )
    db.commit()


if __name__ == "__main__":
    ensure_builtin_gallery_files()
    print("Recursos iniciales de galería generados en", GALLERY_ASSETS_DIR)
