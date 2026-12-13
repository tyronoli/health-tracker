"""Where upload bytes live on disk. The folder is private: no URL ever points into it.

The location is read from settings on every call (not at import time), so tests can point
it at a temporary folder.
"""

from typing import IO

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage


def _storage() -> FileSystemStorage:
    # base_url is left unset on purpose: this storage can never produce a public URL.
    return FileSystemStorage(location=str(settings.UPLOAD_ROOT))


def save(name: str, data: bytes) -> None:
    saved = _storage().save(name, ContentFile(data))
    if saved != name:  # Django renames on a clash; our names are random, so this is a bug
        _storage().delete(saved)
        raise RuntimeError("Upload file name clash")


def open_file(name: str) -> IO[bytes]:
    return _storage().open(name, "rb")


def delete(name: str) -> None:
    """Remove a file. A file that is already gone is not an error."""
    _storage().delete(name)
