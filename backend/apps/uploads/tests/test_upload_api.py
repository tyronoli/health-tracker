import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.core.testing import matrix, prepare
from apps.uploads import services, storage
from apps.uploads.models import Upload

from .samples import JPEG, PDF, PNG, TEXT

pytestmark = pytest.mark.django_db

URL = "/api/uploads/"
KIND = "medicine_image"


def file_(data=JPEG, name="photo.jpg"):
    return SimpleUploadedFile(name, data)


def post(api, data=JPEG, name="photo.jpg", **fields):
    body = {"kind": KIND, "file": file_(data, name), **fields}
    return api.post(URL, body, format="multipart")


def make_upload(owner, data=JPEG, name="photo.jpg", kind=KIND):
    return services.create_upload(owner, kind, file_(data, name))


def detail(upload):
    return f"{URL}{upload.id}/"


def body_of(resp):
    return b"".join(resp.streaming_content)


# ---------- create ----------


def test_upload_a_file(client_for, alex):
    resp = post(client_for(alex))
    assert resp.status_code == 201
    body = resp.json()
    assert body["owner"] == alex.id
    assert (body["kind"], body["content_type"], body["size"]) == (KIND, "image/jpeg", len(JPEG))
    assert body["original_name"] == "photo.jpg"
    assert Upload.objects.get().owner == alex


def test_the_response_never_reveals_the_stored_name(client_for, alex):
    body = post(client_for(alex)).json()
    stored = Upload.objects.get().stored_name
    assert "stored_name" not in body
    assert stored not in str(body)


def test_a_json_body_is_refused(client_for, alex):
    resp = client_for(alex).post(URL, {"kind": KIND}, format="json")
    assert resp.status_code == 415


def test_the_file_is_required(client_for, alex):
    resp = client_for(alex).post(URL, {"kind": KIND}, format="multipart")
    assert resp.status_code == 400
    assert "file" in resp.json()["error"]["fields"]


def test_the_kind_is_required(client_for, alex):
    resp = client_for(alex).post(URL, {"file": file_()}, format="multipart")
    assert resp.status_code == 400
    assert "kind" in resp.json()["error"]["fields"]


def test_an_unknown_kind_is_refused(client_for, alex):
    resp = post(client_for(alex), kind="voice_recording")
    assert resp.status_code == 400
    assert "kind" in resp.json()["error"]["fields"]
    assert Upload.objects.count() == 0


def test_a_disguised_file_is_refused(client_for, alex):
    resp = post(client_for(alex), data=TEXT, name="photo.jpg")
    assert resp.status_code == 400
    assert "file" in resp.json()["error"]["fields"]
    assert Upload.objects.count() == 0


def test_the_quota_is_enforced(client_for, alex, settings):
    settings.UPLOAD_QUOTA_BYTES = len(JPEG)
    api = client_for(alex)
    assert post(api).status_code == 201
    assert post(api).status_code == 400


def test_uploads_are_rate_limited(client_for, alex):
    api = client_for(alex)
    for _ in range(30):
        assert post(api).status_code == 201
    resp = post(api)
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"


def test_malformed_profile_is_a_400(client_for, alex):
    assert post(client_for(alex), profile="abc").status_code == 400


# ---------- details ----------


def test_details(client_for, alex):
    upload = make_upload(alex)
    body = client_for(alex).get(detail(upload)).json()
    assert body["id"] == upload.id
    assert body["content_type"] == "image/jpeg"


# ---------- viewing ----------


def test_the_file_is_served_with_the_detected_type(client_for, alex):
    upload = make_upload(alex, PNG, "pic.png")
    resp = client_for(alex).get(f"{detail(upload)}file/")
    assert resp.status_code == 200
    assert body_of(resp) == PNG
    assert resp["Content-Type"] == "image/png"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert "no-store" in resp["Cache-Control"]
    assert resp["Content-Disposition"].startswith("inline")


def test_a_pdf_is_served_as_a_pdf(client_for, alex):
    upload = make_upload(alex, PDF, "result.pdf", kind="lab_result")
    resp = client_for(alex).get(f"{detail(upload)}file/")
    assert resp["Content-Type"] == "application/pdf"


def test_an_image_tag_that_only_accepts_images_still_works(client_for, alex):
    upload = make_upload(alex)
    resp = client_for(alex).get(f"{detail(upload)}file/", HTTP_ACCEPT="image/png")
    assert resp.status_code == 200


def test_a_missing_file_on_disk_is_a_404(client_for, alex):
    upload = make_upload(alex)
    storage.delete(upload.stored_name)
    assert client_for(alex).get(f"{detail(upload)}file/").status_code == 404


# ---------- downloading (owner only) ----------


def test_the_owner_can_download(client_for, alex):
    upload = make_upload(alex)
    resp = client_for(alex).get(f"{detail(upload)}download/")
    assert resp.status_code == 200
    assert body_of(resp) == JPEG
    assert resp["Content-Disposition"].startswith("attachment")


def test_the_download_name_uses_the_detected_extension(client_for, alex):
    upload = make_upload(alex, PNG, "pic.exe")
    resp = client_for(alex).get(f"{detail(upload)}download/")
    assert "pic.png" in resp["Content-Disposition"]
    assert ".exe" not in resp["Content-Disposition"]


# ---------- who can do what ----------


def test_missing_and_forbidden_uploads_look_identical(client_for, alex, stranger):
    upload = make_upload(alex)
    api = client_for(stranger)
    for suffix in ("", "file/", "download/"):
        real = api.get(f"{detail(upload)}{suffix}")
        missing = api.get(f"{URL}999999/{suffix}")
        assert real.status_code == missing.status_code == 404
        assert real.json() == missing.json()


@pytest.mark.parametrize(
    "method,suffix", [("post", ""), ("get", "1/"), ("get", "1/file/"), ("get", "1/download/")]
)
def test_everything_requires_login(method, suffix):
    assert getattr(APIClient(), method)(URL + suffix).status_code == 401


@pytest.mark.parametrize("state,expected", matrix(403, 403, 403, 403, 403, 201))
def test_caregiver_upload_for_a_profile(client_for, make_link, alex, mum, state, expected):
    prepare(make_link, alex, mum, state)
    resp = post(client_for(alex), profile=mum.id)
    assert resp.status_code == expected
    if expected == 201:
        assert Upload.objects.get().owner == mum  # owned by the recipient, not the caregiver
    else:
        assert Upload.objects.count() == 0


@pytest.mark.parametrize("state,expected", matrix(404, 404, 404, 404, 200, 200))
def test_caregiver_details_and_view(client_for, make_link, alex, mum, state, expected):
    prepare(make_link, alex, mum, state)
    upload = make_upload(mum)
    api = client_for(alex)
    assert api.get(detail(upload)).status_code == expected
    assert api.get(f"{detail(upload)}file/").status_code == expected


@pytest.mark.parametrize("state,expected", matrix(404, 404, 404, 404, 403, 403))
def test_a_caregiver_can_never_download(client_for, make_link, alex, mum, state, expected):
    prepare(make_link, alex, mum, state)
    upload = make_upload(mum)
    assert client_for(alex).get(f"{detail(upload)}download/").status_code == expected


def test_access_is_one_directional(client_for, make_link, alex, mum):
    make_link(alex, mum, status="active", permission="edit")  # alex cares for mum
    upload = make_upload(alex)
    assert client_for(mum).get(detail(upload)).status_code == 404
