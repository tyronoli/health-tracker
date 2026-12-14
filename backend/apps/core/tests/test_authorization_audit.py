from datetime import UTC, datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.appointments.models import Appointment
from apps.care.models import CareLink
from apps.medications.models import DoseLog, Medication, Schedule
from apps.uploads import services as upload_services
from apps.uploads.models import Upload
from apps.uploads.tests.samples import JPEG

from .audit_table import ENDPOINTS, PUBLIC

pytestmark = pytest.mark.django_db


def call(client, method, path, body=None, fmt="json"):
    """GET has no body; everything else sends JSON (or multipart for file uploads)."""
    send = getattr(client, method.lower())
    if method.upper() == "GET":
        return send(path)
    return send(path, body, format=fmt)


# ---------- 1. anonymous callers ----------


@pytest.mark.parametrize("method,route", ENDPOINTS, ids=[f"{m} {r}" for m, r in ENDPOINTS])
def test_anonymous_callers_are_turned_away(method, route):
    resp = call(APIClient(), method, route.replace("{id}", "1"), {})
    if (method, route) in PUBLIC:
        assert resp.status_code in (200, 204, 400)  # works, or complains about the empty body
    else:
        assert resp.status_code == 401


# ---------- 2. a logged-in stranger ----------

SCHEDULE_BODY = {"time_of_day": "08:00", "days_of_week": [0], "start_date": "2026-11-17"}


def _dose_body(w):
    return {"schedule": w["sched"], "scheduled_for": "2026-11-17T08:00:00Z", "status": "taken"}


def _appointment_body(w):
    return {"profile": w["alex"], "title": "Planted", "starts_at": "2026-12-01T03:00:00Z"}


def _upload_body(w):
    return {
        "profile": w["alex"],
        "kind": "medicine_image",
        "file": SimpleUploadedFile("planted.jpg", JPEG),
    }


# (name, method, path with {placeholders}, body or function(world) -> body, expected status)
CASES = [
    # One object that belongs to alex: invisible to a stranger, so 404.
    ("read a medication", "get", "/api/medications/{med}/", None, 404),
    ("edit a medication", "patch", "/api/medications/{med}/", {"name": "Hacked"}, 404),
    ("stop a medication", "delete", "/api/medications/{med}/", None, 404),
    ("refill a medication", "post", "/api/medications/{med}/refill/", {"pills_added": 5}, 404),
    ("list its schedules", "get", "/api/medications/{med}/schedules/", None, 404),
    ("add a schedule", "post", "/api/medications/{med}/schedules/", SCHEDULE_BODY, 404),
    ("edit a schedule", "patch", "/api/schedules/{sched}/", {"pills_per_dose": 9}, 404),
    ("delete a schedule", "delete", "/api/schedules/{sched}/", None, 404),
    ("correct a dose", "patch", "/api/doses/{log}/", {"status": "skipped"}, 404),
    ("log a dose", "post", "/api/doses/", _dose_body, 404),
    ("read an appointment", "get", "/api/appointments/{appt}/", None, 404),
    ("edit an appointment", "patch", "/api/appointments/{appt}/", {"title": "Hacked"}, 404),
    ("delete an appointment", "delete", "/api/appointments/{appt}/", None, 404),
    ("change a link", "patch", "/api/care-links/{link}/", {"permission": "edit"}, 404),
    ("accept a link", "post", "/api/care-links/{link}/accept/", {}, 404),
    ("decline a link", "post", "/api/care-links/{link}/decline/", {}, 404),
    ("revoke a link", "post", "/api/care-links/{link}/revoke/", {}, 404),
    # Asking for alex's whole profile: refused, so 403.
    ("list medications", "get", "/api/medications/?profile={alex}", None, 403),
    ("list appointments", "get", "/api/appointments/?profile={alex}", None, 403),
    ("read today", "get", "/api/doses/today/?profile={alex}", None, 403),
    ("read history", "get", "/api/doses/?profile={alex}", None, 403),
    ("read low supply", "get", "/api/refills/low-supply/?profile={alex}", None, 403),
    (
        "create a medication",
        "post",
        "/api/medications/",
        lambda w: {"profile": w["alex"], "name": "Planted"},
        403,
    ),
    ("create an appointment", "post", "/api/appointments/", _appointment_body, 403),
    ("read upload details", "get", "/api/uploads/{upload}/", None, 404),
    ("view an upload", "get", "/api/uploads/{upload}/file/", None, 404),
    ("download an upload", "get", "/api/uploads/{upload}/download/", None, 404),
    ("delete an upload", "delete", "/api/uploads/{upload}/", None, 404),
    ("upload for someone else", "post", "/api/uploads/", _upload_body, 403),
]


@pytest.fixture
def world(alex, mum, make_link, make_medication, make_schedule, make_dose_log):
    """One of everything, all belonging to alex (the link is alex -> mum, not the stranger)."""
    med = make_medication(alex)
    schedule = make_schedule(med)
    log = make_dose_log(schedule, datetime(2026, 11, 17, 8, 0, tzinfo=UTC), "taken")
    appointment = Appointment.objects.create(
        owner=alex, title="Check-up", starts_at=datetime(2026, 11, 26, 2, 0, tzinfo=UTC)
    )
    link = make_link(alex, mum, status="pending")
    upload = upload_services.create_upload(
        alex, "medicine_image", SimpleUploadedFile("a.jpg", JPEG)
    )
    return {
        "alex": alex.id,
        "med": med.id,
        "sched": schedule.id,
        "log": log.id,
        "appt": appointment.id,
        "link": link.id,
        "upload": upload.id,
    }


def snapshot():
    """Everything a stranger might try to change, in a form we can compare."""
    return {
        "medications": list(
            Medication.objects.values_list("id", "name", "pills_remaining", "active")
        ),
        "schedules": list(Schedule.objects.values_list("id", "pills_per_dose", "active")),
        "logs": list(DoseLog.objects.values_list("id", "status")),
        "appointments": list(Appointment.objects.values_list("id", "title", "status")),
        "links": list(CareLink.objects.values_list("id", "status", "permission")),
        "uploads": list(Upload.objects.values_list("id", "kind", "size")),
    }


@pytest.mark.parametrize("name,method,path,body,expected", CASES, ids=[case[0] for case in CASES])
def test_a_stranger_is_denied_and_nothing_changes(
    client_for, stranger, world, name, method, path, body, expected
):
    before = snapshot()
    payload = body(world) if callable(body) else body

    fmt = "multipart" if path == "/api/uploads/" else "json"
    resp = call(client_for(stranger), method, path.format(**world), payload, fmt)

    assert resp.status_code == expected
    assert snapshot() == before
