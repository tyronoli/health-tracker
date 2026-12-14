import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.testing import matrix, prepare
from apps.uploads import services, storage
from apps.uploads.models import Upload

from .samples import JPEG

pytestmark = pytest.mark.django_db

URL = "/api/uploads/"
PASSWORD = "Tr0ub4dor&3-fake"  # what make_user gives everyone


def make_upload(owner):
    return services.create_upload(owner, "medicine_image", SimpleUploadedFile("p.jpg", JPEG))


def on_disk(upload):
    try:
        storage.open_file(upload.stored_name).close()
    except FileNotFoundError:
        return False
    return True


def detail(upload):
    return f"{URL}{upload.id}/"


# ---------- deleting one upload ----------


def test_the_owner_deletes_the_row_and_the_file(
    client_for, alex, django_capture_on_commit_callbacks
):
    upload = make_upload(alex)
    assert on_disk(upload)

    with django_capture_on_commit_callbacks(execute=True):
        resp = client_for(alex).delete(detail(upload))

    assert resp.status_code == 204
    assert Upload.objects.count() == 0
    assert not on_disk(upload)


def test_the_file_survives_until_the_transaction_commits(
    client_for, alex, django_capture_on_commit_callbacks
):
    upload = make_upload(alex)
    with django_capture_on_commit_callbacks(execute=False):  # commit never "happens"
        client_for(alex).delete(detail(upload))
    assert on_disk(upload)


def test_a_failing_file_delete_does_not_break_the_response(
    client_for, alex, monkeypatch, django_capture_on_commit_callbacks
):
    upload = make_upload(alex)

    def boom(name):
        raise OSError("disk problem")

    monkeypatch.setattr("apps.uploads.signals.storage.delete", boom)
    with django_capture_on_commit_callbacks(execute=True):
        resp = client_for(alex).delete(detail(upload))
    assert resp.status_code == 204
    assert Upload.objects.count() == 0


def test_deleting_frees_quota(client_for, alex, settings):
    settings.UPLOAD_QUOTA_BYTES = len(JPEG)
    api = client_for(alex)
    upload = make_upload(alex)
    api.delete(detail(upload))
    body = {"kind": "medicine_image", "file": SimpleUploadedFile("q.jpg", JPEG)}
    assert api.post(URL, body, format="multipart").status_code == 201


def test_delete_requires_login():
    assert APIClient().delete(f"{URL}1/").status_code == 401


def test_missing_and_forbidden_look_identical(client_for, alex, stranger):
    upload = make_upload(alex)
    api = client_for(stranger)
    real = api.delete(detail(upload))
    missing = api.delete(f"{URL}999999/")
    assert real.status_code == missing.status_code == 404
    assert real.json() == missing.json()
    assert Upload.objects.count() == 1


@pytest.mark.parametrize("state,expected", matrix(404, 404, 404, 404, 403, 204))
def test_caregiver_delete(
    client_for, make_link, alex, mum, state, expected, django_capture_on_commit_callbacks
):
    prepare(make_link, alex, mum, state)
    upload = make_upload(mum)
    with django_capture_on_commit_callbacks(execute=True):
        resp = client_for(alex).delete(detail(upload))
    assert resp.status_code == expected
    assert Upload.objects.count() == (0 if expected == 204 else 1)
    assert on_disk(upload) is (expected != 204)


# ---------- account deletion removes the files too ----------


def test_deleting_an_account_removes_its_files_and_only_its_files(
    client_for, alex, mum, django_capture_on_commit_callbacks
):
    mine = [make_upload(alex), make_upload(alex)]
    hers = make_upload(mum)

    with django_capture_on_commit_callbacks(execute=True):
        resp = client_for(alex).delete("/api/auth/me/", {"password": PASSWORD}, format="json")

    assert resp.status_code == 204
    assert not User.objects.filter(pk=alex.pk).exists()
    assert not any(on_disk(u) for u in mine)
    assert on_disk(hers)
    assert Upload.objects.filter(owner=mum).count() == 1
