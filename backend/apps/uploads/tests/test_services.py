import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError

from apps.uploads import services, storage
from apps.uploads.models import Upload

from .samples import HTML, JPEG, PDF, PNG, TEXT

pytestmark = pytest.mark.django_db

KIND = "medicine_image"


def make_file(data=JPEG, name="photo.jpg"):
    return SimpleUploadedFile(name, data)


def stored_files(settings):
    root = settings.UPLOAD_ROOT
    return sorted(p.name for p in root.iterdir()) if root.exists() else []


# ---------- the happy path ----------


def test_a_valid_image_is_stored(alex, settings):
    upload = services.create_upload(alex, KIND, make_file())

    assert upload.owner == alex
    assert upload.kind == KIND
    assert upload.content_type == "image/jpeg"
    assert upload.size == len(JPEG)
    assert upload.stored_name.endswith(".jpg")
    assert stored_files(settings) == [upload.stored_name]
    with storage.open_file(upload.stored_name) as handle:
        assert handle.read() == JPEG


def test_a_pdf_is_accepted(alex):
    upload = services.create_upload(alex, "lab_result", make_file(PDF, "result.pdf"))
    assert (upload.content_type, upload.stored_name.endswith(".pdf")) == ("application/pdf", True)


# ---------- names ----------


def test_the_stored_name_never_contains_the_original(alex):
    upload = services.create_upload(alex, KIND, make_file(name="my-secret-photo.jpg"))
    assert "secret" not in upload.stored_name
    assert upload.original_name == "my-secret-photo.jpg"


def test_a_path_in_the_name_is_stripped(alex, settings):
    upload = services.create_upload(alex, KIND, make_file(name="../../etc/passwd.jpg"))
    assert upload.original_name == "passwd.jpg"
    assert stored_files(settings) == [upload.stored_name]  # nothing escaped the folder


def test_windows_paths_and_control_characters_are_cleaned(alex):
    upload = services.create_upload(alex, KIND, make_file(name="C:\\Users\\x\\pic\n.jpg"))
    assert upload.original_name == "pic.jpg"


def test_a_very_long_name_is_cut(alex):
    upload = services.create_upload(alex, KIND, make_file(name="a" * 500 + ".jpg"))
    assert len(upload.original_name) <= 200


def test_the_extension_comes_from_the_content_not_the_name(alex):
    upload = services.create_upload(alex, KIND, make_file(PNG, "pic.exe"))
    assert upload.content_type == "image/png"
    assert upload.stored_name.endswith(".png")


# ---------- refusals leave nothing behind ----------


@pytest.mark.parametrize("data", [TEXT, HTML, b""])
def test_the_wrong_type_is_refused(alex, settings, data):
    with pytest.raises(ValidationError) as caught:
        services.create_upload(alex, KIND, make_file(data, "fake.jpg"))
    assert "file" in caught.value.detail
    assert Upload.objects.count() == 0
    assert stored_files(settings) == []


def test_a_file_over_the_size_limit_is_refused(alex, settings):
    settings.UPLOAD_MAX_BYTES = len(JPEG) - 1
    with pytest.raises(ValidationError):
        services.create_upload(alex, KIND, make_file())
    assert Upload.objects.count() == 0
    assert stored_files(settings) == []


def test_a_file_exactly_at_the_limit_is_fine(alex, settings):
    settings.UPLOAD_MAX_BYTES = len(JPEG)
    assert services.create_upload(alex, KIND, make_file()).size == len(JPEG)


def test_an_unknown_kind_is_refused(alex):
    with pytest.raises(ValidationError) as caught:
        services.create_upload(alex, "voice_recording", make_file())
    assert "kind" in caught.value.detail


# ---------- the quota ----------


def test_the_quota_is_enforced(alex, settings):
    settings.UPLOAD_QUOTA_BYTES = len(JPEG) * 2
    services.create_upload(alex, KIND, make_file())
    services.create_upload(alex, KIND, make_file())
    with pytest.raises(ValidationError) as caught:
        services.create_upload(alex, KIND, make_file())
    assert "file" in caught.value.detail
    assert Upload.objects.filter(owner=alex).count() == 2


def test_the_quota_is_per_person(alex, mum, settings):
    settings.UPLOAD_QUOTA_BYTES = len(JPEG)
    services.create_upload(alex, KIND, make_file())
    assert services.create_upload(mum, KIND, make_file()).owner == mum


def test_deleting_frees_quota(alex, settings):
    settings.UPLOAD_QUOTA_BYTES = len(JPEG)
    first = services.create_upload(alex, KIND, make_file())
    first.delete()
    assert services.create_upload(alex, KIND, make_file()).owner == alex


# ---------- failure while writing ----------


def test_a_failed_write_leaves_no_database_row(alex, monkeypatch):
    def boom(name, data):
        raise OSError("disk full")

    monkeypatch.setattr(services.storage, "save", boom)
    with pytest.raises(OSError):
        services.create_upload(alex, KIND, make_file())
    assert Upload.objects.count() == 0


def test_storage_delete_ignores_a_missing_file():
    storage.delete("does-not-exist.jpg")  # must not raise
