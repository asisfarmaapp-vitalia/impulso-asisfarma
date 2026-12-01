"""Download Nunito static TTF fonts from Google Fonts (TTF User-Agent) and save OFL license."""

from pathlib import Path
import re
import urllib.request


BASE_DIR = Path(__file__).resolve().parent.parent
FONTS_DIR = BASE_DIR / "app" / "web" / "assets" / "fonts"

CSS_URL = "https://fonts.googleapis.com/css2?family=Nunito:ital,wght@0,400;0,600;0,700;0,800;1,600&display=swap"
OFL_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/nunito/OFL.txt"


def main() -> None:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    # Using a legacy User-Agent returns .ttf URLs from Google Fonts CSS2
    req = urllib.request.Request(CSS_URL, headers={"User-Agent": "Mozilla/5.0 (compatible; Python)"})
    css_text = urllib.request.urlopen(req).read().decode("utf-8")

    # Parse @font-face blocks
    blocks = re.findall(r"@font-face\s*\{([^}]+)\}", css_text)
    weight_map = {
        ("normal", "400"): "Nunito-Regular.ttf",
        ("normal", "600"): "Nunito-SemiBold.ttf",
        ("italic", "600"): "Nunito-SemiBoldItalic.ttf",
        ("normal", "700"): "Nunito-Bold.ttf",
        ("normal", "800"): "Nunito-ExtraBold.ttf",
    }

    for block in blocks:
        style_m = re.search(r"font-style:\s*(\w+)", block)
        weight_m = re.search(r"font-weight:\s*(\d+)", block)
        url_m = re.search(r"url\((https://[^)]+)\)", block)
        if not (style_m and weight_m and url_m):
            continue
        key = (style_m.group(1), weight_m.group(1))
        if key in weight_map:
            out_name = weight_map[key]
            dest = FONTS_DIR / out_name
            urllib.request.urlretrieve(url_m.group(1), dest)
            print(f"Descargado {out_name} -> {dest.stat().st_size} bytes")

    try:
        urllib.request.urlretrieve(OFL_URL, FONTS_DIR / "OFL.txt")
        print("Descargado OFL.txt")
    except Exception as exc:
        print(f"Aviso OFL.txt: {exc}")


if __name__ == "__main__":
    main()
