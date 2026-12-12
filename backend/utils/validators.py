"""Small reusable input checks."""
import re
from urllib.parse import urlparse

_MEDIA_RE = re.compile(r"^/uploads/[A-Za-z0-9_\-/]+\.(png|jpg|jpeg|webp)$")


def clean_url(value: str | None) -> str | None:
    """Accept only http/https links (blocks javascript: and other tricks)."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Enter a valid link starting with http:// or https://")
    if len(value) > 255:
        raise ValueError("Link is too long (max 255 characters)")
    return value


def clean_media(value: str | None) -> str | None:
    """A logo/icon must be a file we uploaded, or an http(s) image link."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if _MEDIA_RE.match(value):
        return value
    return clean_url(value)


def clean_icon(value: str | None) -> str | None:
    """Category icon: a Font Awesome class like 'fa-solid fa-shirt' or an uploaded image path."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if re.fullmatch(r"[A-Za-z0-9 \-]{2,100}", value) or _MEDIA_RE.match(value):
        return value
    raise ValueError("Icon must be a Font Awesome class (e.g. 'fa-solid fa-shirt') or an uploaded image")


def blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def like_pattern(term: str) -> str:
    """Escape % and _ so a search for '50%' is a plain-text search, not a wildcard."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
