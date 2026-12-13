"""Tiny fake files that start with the right bytes. Not real images, just enough to be sniffed."""

JPEG = b"\xff\xd8\xff\xe0" + b"fake jpeg body" * 4
PNG = b"\x89PNG\r\n\x1a\n" + b"fake png body" * 4
WEBP = b"RIFF" + b"\x24\x00\x00\x00" + b"WEBP" + b"fake webp body" * 2
PDF = b"%PDF-1.7\n" + b"fake pdf body" * 4
TEXT = b"just some text, not an image"
HTML = b"<html><script>alert(1)</script></html>"
