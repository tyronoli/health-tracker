import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.care.models import CareLink, Category
from apps.care.permissions import can_access_profile, check_object_access, get_target_profile
from apps.uploads import services as upload_services
from apps.uploads.models import Upload
from apps.uploads.tests.samples import JPEG

pytestmark = pytest.mark.django_db

ALL = list(Category)


def switches(**on):
    """Every switch off except the named ones: switches(medications=True)."""
    return {f"share_{c.value}": on.get(c.value, False) for c in ALL}


def set_switch(link, category, value):
    CareLink.objects.filter(pk=link.pk).update(**{f"share_{category}": value})


def make_upload(owner, kind):
    return upload_services.create_upload(owner, kind, SimpleUploadedFile("f.jpg", JPEG))


# ---------- the switches themselves ----------


def test_every_category_has_a_switch_on_the_link():
    for category in Category:
        assert hasattr(CareLink, f"share_{category.value}")


def test_a_new_link_shares_what_the_invitation_promises(make_link, alex, mum):
    link = make_link(alex, mum)
    assert (
        link.share_medications,
        link.share_appointments,
        link.share_lab_results,
        link.share_measurements,
    ) == (True, True, False, False)


# ---------- the permission helpers ----------


@pytest.mark.parametrize("category", ALL)
def test_only_a_switched_on_category_is_reachable(make_link, alex, mum, category):
    make_link(alex, mum, permission="edit", **switches(**{category.value: True}))
    for other in ALL:
        expected = other == category
        assert can_access_profile(alex, mum, category=other) is expected
        assert can_access_profile(alex, mum, category=other, write=True) is expected


def test_without_a_category_any_active_link_counts(make_link, alex, mum):
    make_link(alex, mum, **switches())  # everything off
    assert can_access_profile(alex, mum)  # the profile list still shows mum


def test_a_hidden_category_is_denied_like_no_link(make_link, alex, mum):
    make_link(alex, mum, permission="edit", **switches(appointments=True))
    with pytest.raises(PermissionDenied):
        get_target_profile(alex, mum.id, category=Category.MEDICATIONS)
    with pytest.raises(PermissionDenied):
        get_target_profile(alex, mum.id, write=True, category=Category.MEDICATIONS)
    assert get_target_profile(alex, mum.id, category=Category.APPOINTMENTS) == mum
    with pytest.raises(NotFound):
        check_object_access(alex, mum, category=Category.MEDICATIONS)
    check_object_access(alex, mum, category=Category.APPOINTMENTS)  # no error


def test_view_only_is_still_403_for_a_visible_category(make_link, alex, mum):
    make_link(alex, mum, permission="view")
    with pytest.raises(PermissionDenied):
        check_object_access(alex, mum, write=True, category=Category.MEDICATIONS)


def send(client, method, path, body):
    return getattr(client, method)(path, body, format="json")


# ---------- through the API ----------


def test_hidden_medications_look_exactly_like_no_access(
    client_for, make_link, make_medication, make_schedule, alex, mum, stranger
):
    make_link(alex, mum, permission="edit", **switches(appointments=True))
    med = make_medication(mum)
    schedule = make_schedule(med)
    api, outsider = client_for(alex), client_for(stranger)

    for method, path, body in [
        ("get", f"/api/medications/?profile={mum.id}", None),
        ("get", f"/api/doses/today/?profile={mum.id}", None),
        ("get", f"/api/doses/?profile={mum.id}", None),
        ("get", f"/api/refills/low-supply/?profile={mum.id}", None),
        ("post", "/api/medications/", {"profile": mum.id, "name": "X"}),
        ("get", f"/api/medications/{med.id}/", None),
        ("patch", f"/api/medications/{med.id}/", {"name": "X"}),
        ("post", f"/api/medications/{med.id}/refill/", {"pills_added": 5}),
        ("get", f"/api/medications/{med.id}/schedules/", None),
        ("patch", f"/api/schedules/{schedule.id}/", {"pills_per_dose": 3}),
        (
            "post",
            "/api/doses/",
            {"schedule": schedule.id, "scheduled_for": "2026-11-17T08:00:00Z", "status": "taken"},
        ),
    ]:
        hidden = send(api, method, path, body)
        nothing = send(outsider, method, path, body)
        assert hidden.status_code == nothing.status_code, path
        assert hidden.json() == nothing.json(), path
        assert hidden.status_code in (403, 404)


def test_hidden_appointments_but_visible_medications(
    client_for, make_link, make_medication, make_appointment, alex, mum
):
    make_link(alex, mum, permission="edit", **switches(medications=True))
    med = make_medication(mum)
    appt = make_appointment(mum)
    api = client_for(alex)

    assert api.get("/api/appointments/", {"profile": mum.id}).status_code == 403
    assert api.get(f"/api/appointments/{appt.id}/").status_code == 404
    assert api.delete(f"/api/appointments/{appt.id}/").status_code == 404
    assert api.get(f"/api/medications/{med.id}/").status_code == 200


def test_switching_a_category_on_opens_it_immediately(
    client_for, make_link, make_appointment, alex, mum
):
    link = make_link(alex, mum, **switches())
    make_appointment(mum)
    api = client_for(alex)
    assert api.get("/api/appointments/", {"profile": mum.id}).status_code == 403
    set_switch(link, "appointments", True)
    assert api.get("/api/appointments/", {"profile": mum.id}).status_code == 200


def test_the_owner_is_never_limited(client_for, make_link, make_medication, alex, mum):
    make_link(alex, mum, **switches())
    make_medication(mum)
    assert client_for(mum).get("/api/medications/").status_code == 200


# ---------- uploads follow the category of their kind ----------


def test_every_upload_kind_has_a_category():
    for kind in Upload.Kind.values:
        assert upload_services.category_for_kind(kind) is not None


def test_uploads_follow_their_category(client_for, make_link, alex, mum):
    link = make_link(alex, mum, permission="edit")  # medications on, lab results off
    image = make_upload(mum, "medicine_image")
    lab = make_upload(mum, "lab_result")
    api = client_for(alex)

    assert api.get(f"/api/uploads/{image.id}/").status_code == 200
    assert api.get(f"/api/uploads/{image.id}/file/").status_code == 200
    assert api.get(f"/api/uploads/{lab.id}/").status_code == 404
    assert api.get(f"/api/uploads/{lab.id}/file/").status_code == 404
    assert api.delete(f"/api/uploads/{lab.id}/").status_code == 404

    set_switch(link, "lab_results", True)
    assert api.get(f"/api/uploads/{lab.id}/file/").status_code == 200


def test_uploading_for_someone_needs_the_category_too(client_for, make_link, alex, mum):
    make_link(alex, mum, permission="edit")  # lab results off

    def post(kind):
        body = {"kind": kind, "profile": mum.id, "file": SimpleUploadedFile("f.jpg", JPEG)}
        return client_for(alex).post("/api/uploads/", body, format="multipart")

    assert post("lab_result").status_code == 403
    assert post("medicine_image").status_code == 201
