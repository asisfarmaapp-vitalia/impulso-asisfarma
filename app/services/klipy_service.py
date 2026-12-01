"""KLIPY API client and safe GIF downloader for IMPULSO - Asisfarma."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from app.core.exceptions import AppError
from app.services.giphy_service import GiphyGifItem, download_cdn_gif, is_allowed_cdn_url


KLIPY_API_BASE = "https://api.klipy.com/api/v1"


def search_klipy_gifs(api_key: str, query: str = "", limit: int = 12) -> list[GiphyGifItem]:
    """Query KLIPY Search or Trending GIF endpoint."""
    key = (api_key or "").strip()
    if not key:
        return []

    clean_q = (query or "").strip()
    safe_limit = min(max(limit, 1), 24)
    params: dict[str, str | int] = {
        "page": 1,
        "per_page": safe_limit,
        "locale": "es",
    }
    safe_key = quote(key, safe="")
    if clean_q:
        endpoint = f"{KLIPY_API_BASE}/{safe_key}/gifs/search"
        params["q"] = clean_q
    else:
        endpoint = f"{KLIPY_API_BASE}/{safe_key}/gifs/trending"

    url = f"{endpoint}?{urlencode(params)}"
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "IMPULSO-Asisfarma/1.0"})
    try:
        with urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raise AppError(f"Error al consultar KLIPY (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError) as exc:
        raise AppError("No fue posible conectarse con KLIPY en este momento.") from exc

    outer_data = payload.get("data") or {}
    raw_items = outer_data.get("data") if isinstance(outer_data, dict) else outer_data
    if not isinstance(raw_items, list):
        return []

    results: list[GiphyGifItem] = []
    for item in raw_items:
        file_obj = item.get("file") or {}
        preview = (
            ((file_obj.get("sm") or {}).get("gif") or {}).get("url")
            or ((file_obj.get("xs") or {}).get("gif") or {}).get("url")
            or ((file_obj.get("md") or {}).get("gif") or {}).get("url")
            or ""
        )
        download = (
            ((file_obj.get("md") or {}).get("gif") or {}).get("url")
            or ((file_obj.get("hd") or {}).get("gif") or {}).get("url")
            or preview
        )
        gif_id = str(item.get("slug") or item.get("id") or "").strip()
        if (
            not gif_id
            or not is_allowed_cdn_url(preview, ("klipy.com",))
            or not is_allowed_cdn_url(download, ("klipy.com",))
        ):
            continue
        title = str(item.get("title") or "GIF de KLIPY").strip() or "GIF de KLIPY"
        results.append(
            GiphyGifItem(
                id=gif_id[:64],
                title=title[:120],
                preview_url=preview,
                download_url=download,
            )
        )
    return results


def download_klipy_gif(url: str, max_bytes: int) -> bytes:
    """Download a GIF from an allowed KLIPY CDN URL up to max_bytes."""
    return download_cdn_gif(url, ("klipy.com",), max_bytes)
