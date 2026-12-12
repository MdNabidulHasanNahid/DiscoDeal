def detect_image_type(head: bytes) -> str | None:
    """Look at the file's first bytes, not its name. Only JPG, PNG and WEBP are accepted (no SVG: it can carry scripts)."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None
