import json
from datetime import UTC, datetime

import pytest
from rest_framework.test import APIClient

from apps.appointments.models import Appointment
from apps.medications.models import DoseLog
from apps.reminders.models import PushSubscription

pytestmark = pytest.mark.django_db

URL = "/api/export/"
EIGHT = datetime(2026, 11, 17, 8, 0, tzinfo=UTC)


def export(user, client_for):
    resp = client_for(user).get(URL)
    assert resp.status_code == 200
    return resp, resp.json()


def test_the_export_has_all_sections_and_is_a_download(client_for, alex):
    resp, body = export(alex, client_for)
    assert resp["Content-Disposition"].startswith('attachment; filename="health-tracker-export-')
    assert resp["Content-Disposition"].endswith('.json"')
    assert set(body) == {
        "exported_at",
        "profile",
        "notification_settings",
        "medications",
        "dose_logs",
        "appointments",
        "care_links",
    }
    assert body["profile"] == {
        "id": alex.id,
        "email": "alex@example.com",
        "display_name": "Alex",
        "timezone": "UTC",
    }
    assert body["notification_settings"]["email_enabled"] is True


def test_a_new_user_gets_empty_lists(client_for, alex):
    _, body = export(alex, client_for)
    for section in ("medications", "dose_logs", "appointments", "care_links"):
        assert body[section] == []


def test_my_medications_schedules_logs_and_appointments_are_included(
    client_for, alex, make_medication, make_schedule, make_dose_log
):
    med = make_medication(alex, name="Metformin", instructions="with food")
    schedule = make_schedule(med, pills_per_dose=2)
    make_dose_log(schedule, EIGHT, "taken", note="after lunch", pills_used=2)
    Appointment.objects.create(
        owner=alex, title="Chest X-ray", type="imaging", starts_at=EIGHT, preparation="No food"
    )

    _, body = export(alex, client_for)

    [m] = body["medications"]
    assert (m["name"], m["instructions"], m["pills_remaining"]) == ("Metformin", "with food", 30)
    assert m["schedules"] == [
        {
            "id": schedule.id,
            "time_of_day": "08:00",
            "days_of_week": [0, 1, 2, 3, 4, 5, 6],
            "start_date": "2026-01-01",
            "end_date": None,
            "pills_per_dose": 2,
            "active": True,
        }
    ]
    [log] = body["dose_logs"]
    assert (log["status"], log["note"], log["pills_used"]) == ("taken", "after lunch", 2)
    assert log["scheduled_for"] == "2026-11-17T08:00:00Z"
    [appt] = body["appointments"]
    assert (appt["title"], appt["type"], appt["preparation"]) == (
        "Chest X-ray",
        "imaging",
        "No food",
    )


def test_stopped_medications_and_logs_of_deleted_schedules_are_kept(
    client_for, alex, make_medication, make_schedule, make_dose_log
):
    med = make_medication(alex, active=False)
    schedule = make_schedule(med)
    make_dose_log(schedule, EIGHT, "taken")
    schedule.delete()  # the log stays, with schedule = None

    _, body = export(alex, client_for)

    assert body["medications"][0]["active"] is False
    assert body["dose_logs"][0]["schedule"] is None
    assert DoseLog.objects.count() == 1


def test_other_peoples_data_is_never_included(
    client_for, make_link, make_medication, alex, mum, stranger
):
    make_link(alex, mum, status="active", permission="edit")  # alex may edit mum's profile
    make_medication(mum, name="Mums pills")
    make_medication(stranger, name="Strangers pills")
    Appointment.objects.create(owner=mum, title="Mums scan", starts_at=EIGHT)

    resp, body = export(alex, client_for)

    text = resp.content.decode()
    assert "Mums pills" not in text and "Strangers pills" not in text and "Mums scan" not in text
    assert body["medications"] == [] and body["appointments"] == []


def test_care_links_show_the_other_person_by_name_only(client_for, make_link, alex, mum):
    make_link(alex, mum, status="active", permission="edit")

    resp, alex_body = export(alex, client_for)
    _, mum_body = export(mum, client_for)

    assert [
        (c["role"], c["person"], c["permission"], c["status"]) for c in alex_body["care_links"]
    ] == [("caregiver", "Mum", "edit", "active")]
    assert [(c["role"], c["person"]) for c in mum_body["care_links"]] == [("recipient", "Alex")]
    assert "mum@example.com" not in resp.content.decode()


def test_secrets_are_never_included(client_for, alex):
    PushSubscription.objects.create(
        user=alex,
        endpoint="https://push.example.com/send/secret-endpoint",
        p256dh="SECRET-P256DH",
        auth="SECRET-AUTH",
    )
    text = client_for(alex).get(URL).content.decode()
    for secret in ("SECRET-P256DH", "SECRET-AUTH", "secret-endpoint", "pbkdf2", "password"):
        assert secret not in text


def test_the_download_is_valid_json_with_utc_times(client_for, alex):
    resp = client_for(alex).get(URL)
    assert json.loads(resp.content)["exported_at"].endswith("Z")


def test_only_get_is_allowed(client_for, alex):
    api = client_for(alex)
    assert api.post(URL, {}, format="json").status_code == 405
    assert api.delete(URL).status_code == 405


def test_it_requires_login():
    assert APIClient().get(URL).status_code == 401


def test_it_is_rate_limited_per_user(client_for, alex, mum):
    api = client_for(alex)
    for _ in range(5):
        assert api.get(URL).status_code == 200
    resp = api.get(URL)
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"
    assert client_for(mum).get(URL).status_code == 200
