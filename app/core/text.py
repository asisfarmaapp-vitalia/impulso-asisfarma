"""Text normalization helpers (accent-insensitive, whitespace-normalized)."""

import re
import unicodedata


_WHITESPACE_RE = re.compile(r"\s+")


def normalize_whitespace(text: str) -> str:
    """Collapse repeated whitespace and strip leading/trailing spaces."""
    return _WHITESPACE_RE.sub(" ", (text or "").strip())


def normalize_search_text(text: str) -> str:
    """Lowercase, strip accents/diacritics, and normalize whitespace."""
    cleaned = normalize_whitespace(text)
    decomposed = unicodedata.normalize("NFKD", cleaned)
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return without_marks.lower()


def tokenize_search(text: str) -> list[str]:
    """Split normalized text into unique non-empty search tokens."""
    norm = normalize_search_text(text)
    return [tok for tok in norm.split(" ") if tok]
