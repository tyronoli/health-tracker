import pytest

from apps.uploads.validation import EXTENSIONS, detect_content_type

from .samples import HTML, JPEG, PDF, PNG, TEXT, WEBP


@pytest.mark.parametrize(
    "data,expected",
    [
        (JPEG, "image/jpeg"),
        (PNG, "image/png"),
        (WEBP, "image/webp"),
        (PDF, "application/pdf"),
    ],
)
def test_allowed_types_are_recognised_by_their_bytes(data, expected):
    assert detect_content_type(data) == expected


@pytest.mark.parametrize(
    "data",
    [
        TEXT,
        HTML,
        b"",
        b"\xff\xd8",  # too short to be a JPEG
        b"RIFF\x24\x00\x00\x00WAVE",  # RIFF container, but a sound file, not WebP
        b"MZ\x90\x00",  # a Windows program
    ],
)
def test_everything_else_is_refused(data):
    assert detect_content_type(data) is None


def test_every_allowed_type_has_an_extension():
    assert set(EXTENSIONS) == {"image/jpeg", "image/png", "image/webp", "application/pdf"}
