"""Decide what a file really is from its first bytes, not from its name.

A name like "photo.jpg" proves nothing: anyone can rename a program. The first bytes of
a real JPEG, PNG, WebP or PDF are fixed by the format, so we check those ("magic bytes").

This only proves the file STARTS like one of these formats. A PDF can still contain
active content, so files are always served with the type we detected, never the type the
user claimed (see CONTEXT.md rule 18).
"""

JPEG = "image/jpeg"
PNG = "image/png"
WEBP = "image/webp"
PDF = "application/pdf"

# The extension used on disk. It comes from the detected type, never from the user's name.
EXTENSIONS = {JPEG: ".jpg", PNG: ".png", WEBP: ".webp", PDF: ".pdf"}


def detect_content_type(head: bytes) -> str | None:
    """The content type of a file, from its first bytes, or None if it is not allowed."""
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":  # RIFF is also used for audio
        return WEBP
    if head.startswith(b"%PDF-"):
        return PDF
    return None
