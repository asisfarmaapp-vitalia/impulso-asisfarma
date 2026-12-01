"""GIPHY API client and safe GIF downloader for IMPULSO - Asisfarma."""

from dataclasses import dataclass
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from app.core.exceptions import AppError


GIPHY_API_BASE = "https://api.giphy.com/v1/gifs"


@dataclass(slots=True)
class GiphyGifItem:
    id: str
    title: str
    preview_url: str
    download_url: str


def is_allowed_cdn_url(url: str, allowed_domains: tuple[str, ...]) -> bool:
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return any(host == dom or host.endswith(f".{dom}") for dom in allowed_domains)


def _is_allowed_giphy_media_url(url: str) -> bool:
    return is_allowed_cdn_url(url, ("giphy.com",))


def search_giphy_gifs(api_key: str, query: str = "", limit: int = 12) -> list[GiphyGifItem]:
    """Query GIPHY Search or Trending endpoint with corporate-safe rating=g."""
    key = (api_key or "").strip()
    if not key:
        return []

    clean_q = (query or "").strip()
    safe_limit = min(max(limit, 1), 24)
    params: dict[str, str | int] = {
        "api_key": key,
        "limit": safe_limit,
        "rating": "g",
    }
    if clean_q:
        endpoint = f"{GIPHY_API_BASE}/search"
        params["q"] = clean_q
        params["lang"] = "es"
    else:
        endpoint = f"{GIPHY_API_BASE}/trending"

    url = f"{endpoint}?{urlencode(params)}"
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "IMPULSO-Asisfarma/1.0"})
    try:
        with urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raise AppError(f"Error al consultar GIPHY (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError) as exc:
        raise AppError("No fue posible conectarse con GIPHY en este momento.") from exc

    results: list[GiphyGifItem] = []
    for item in payload.get("data", []):
        images = item.get("images") or {}
        preview = (
            (images.get("fixed_width_small") or {}).get("url")
            or (images.get("fixed_height_small") or {}).get("url")
            or (images.get("fixed_height") or {}).get("url")
            or ""
        )
        download = (
            (images.get("fixed_height") or {}).get("url")
            or (images.get("downsized") or {}).get("url")
            or preview
        )
        gif_id = str(item.get("id") or "").strip()
        if not gif_id or not _is_allowed_giphy_media_url(preview) or not _is_allowed_giphy_media_url(download):
            continue
        title = str(item.get("title") or "GIF de GIPHY").strip() or "GIF de GIPHY"
        results.append(
            GiphyGifItem(
                id=gif_id,
                title=title[:120],
                preview_url=preview,
                download_url=download,
            )
        )
    return results


def download_cdn_gif(url: str, allowed_domains: tuple[str, ...], max_bytes: int) -> bytes:
    """Download a GIF from an allowed HTTPS CDN domain up to max_bytes."""
    if not is_allowed_cdn_url(url, allowed_domains):
        raise AppError("La URL del GIF no pertenece a un dominio permitido.")

    req = Request(url, headers={"User-Agent": "IMPULSO-Asisfarma/1.0"})
    try:
        with urlopen(req, timeout=12) as resp:
            raw = resp.read(max_bytes + 1)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise AppError("No se pudo descargar el GIF seleccionado.") from exc

    if len(raw) > max_bytes:
        raise AppError("El GIF seleccionado supera el tamaño máximo permitido.")
    if not raw:
        raise AppError("El archivo descargado está vacío.")
    return raw


def download_giphy_gif(url: str, max_bytes: int) -> bytes:
    """Download a GIF from an allowed GIPHY CDN URL up to max_bytes."""
    return download_cdn_gif(url, ("giphy.com",), max_bytes)
