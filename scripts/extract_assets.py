"""Extract Base64 images from the reference HTML into standalone static files."""

import base64
from pathlib import Path
import re


BASE_DIR = Path(__file__).resolve().parent.parent
HTML_PATH = BASE_DIR / "references" / "IMPULSO_pagina_postulaciones.html"
LOGOS_DIR = BASE_DIR / "app" / "web" / "assets" / "logos"
IMAGES_DIR = BASE_DIR / "app" / "web" / "assets" / "images"


def main() -> None:
    content = HTML_PATH.read_text(encoding="latin-1")
    LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    targets = {
        "asis": LOGOS_DIR / "asisfarma.png",
        "imp": LOGOS_DIR / "impulso.png",
        "ill": IMAGES_DIR / "ilustracion_inferior.jpg",
    }

    for key, out_path in targets.items():
        pattern = rf'{key}:"data:image/[a-zA-Z]+;base64,([^"]+)"'
        match = re.search(pattern, content)
        if not match:
            raise RuntimeError(f"No se encontró el recurso Base64 '{key}' en {HTML_PATH}")
        raw_bytes = base64.b64decode(match.group(1))
        out_path.write_bytes(raw_bytes)
        print(f"Extraido {key} -> {out_path} ({len(raw_bytes)} bytes)")


if __name__ == "__main__":
    main()
