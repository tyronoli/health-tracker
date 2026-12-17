import json
from datetime import UTC, datetime
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.appointments.models import Appointment
from apps.medications.models import DoseLog
from apps.reminders.models import PushSubscription
from apps.uploads import services as upload_services
from apps.uploads.tests.samples import JPEG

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
        "uploads",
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
    for section in ("medications", "dose_logs", "appointments", "care_links", "uploads"):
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


# ---------- the Excel version ----------

XLSX = "/api/export/?as=xlsx"
SHEETS = [
    "Profile",
    "Settings",
    "Medications",
    "Schedules",
    "Dose logs",
    "Appointments",
    "Care links",
    "Uploads",
]


def workbook(resp):
    return load_workbook(BytesIO(resp.content))


def table(ws):
    """A sheet as a list of dicts, using the first row as the column names."""
    rows = list(ws.iter_rows(values_only=True))
    return [dict(zip(rows[0], row, strict=True)) for row in rows[1:]]


def all_text(wb):
    return " ".join(
        str(cell)
        for ws in wb.worksheets
        for row in ws.iter_rows(values_only=True)
        for cell in row
        if cell is not None
    )


def test_excel_is_a_download_with_all_sheets(client_for, alex):
    resp = client_for(alex).get(XLSX)
    assert resp.status_code == 200
    assert resp["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert resp["Content-Disposition"].startswith('attachment; filename="health-tracker-export-')
    assert resp["Content-Disposition"].endswith('.xlsx"')
    assert workbook(resp).sheetnames == SHEETS


def test_the_profile_and_settings_sheets_hold_my_details(client_for, alex):
    wb = workbook(client_for(alex).get(XLSX))
    profile = {row[0]: row[1] for row in wb["Profile"].iter_rows(min_row=2, values_only=True)}
    assert profile["email"] == "alex@example.com"
    assert profile["exported_at"].endswith("Z")
    settings = {row[0]: row[1] for row in wb["Settings"].iter_rows(min_row=2, values_only=True)}
    assert settings["email_enabled"] is True


def test_medications_schedules_logs_and_appointments_are_in_their_sheets(
    client_for, alex, make_medication, make_schedule, make_dose_log
):
    med = make_medication(alex, name="Metformin")
    schedule = make_schedule(med, pills_per_dose=2)
    make_dose_log(schedule, EIGHT, "taken", note="after lunch", pills_used=2)
    Appointment.objects.create(owner=alex, title="Chest X-ray", starts_at=EIGHT)

    wb = workbook(client_for(alex).get(XLSX))

    [m] = table(wb["Medications"])
    assert (m["name"], m["pills_remaining"], m["active"]) == ("Metformin", 30, True)
    [s] = table(wb["Schedules"])
    assert (s["medication"], s["time_of_day"], s["pills_per_dose"]) == ("Metformin", "08:00", 2)
    assert s["days_of_week"] == "0, 1, 2, 3, 4, 5, 6"
    [log] = table(wb["Dose logs"])
    assert (log["medication"], log["status"], log["note"]) == ("Metformin", "taken", "after lunch")
    assert log["scheduled_for"] == "2026-11-17T08:00:00Z"
    [appt] = table(wb["Appointments"])
    assert appt["title"] == "Chest X-ray"


def test_text_that_looks_like_a_formula_is_stored_as_text(
    client_for, alex, make_medication, make_schedule, make_dose_log
):
    schedule = make_schedule(make_medication(alex))
    make_dose_log(schedule, EIGHT, "taken", note='=HYPERLINK("http://evil.example","click")')

    wb = workbook(client_for(alex).get(XLSX))

    ws = wb["Dose logs"]
    header = [cell.value for cell in ws[1]]
    cell = ws.cell(row=2, column=header.index("note") + 1)
    assert cell.data_type == "s"  # text, never a formula
    assert cell.value.startswith("=HYPERLINK")


def test_control_characters_do_not_break_the_file(
    client_for, alex, make_medication, make_schedule, make_dose_log
):
    schedule = make_schedule(make_medication(alex))
    make_dose_log(schedule, EIGHT, "taken", note="bad\x07char")

    resp = client_for(alex).get(XLSX)

    assert resp.status_code == 200
    assert table(workbook(resp)["Dose logs"])[0]["note"] == "badchar"


def test_the_excel_file_never_contains_other_peoples_data_or_secrets(
    client_for, make_link, make_medication, alex, mum
):
    make_link(alex, mum, status="active", permission="edit")
    make_medication(mum, name="Mums pills")
    PushSubscription.objects.create(
        user=alex,
        endpoint="https://push.example.com/send/x",
        p256dh="SECRET-P256DH",
        auth="SECRET-AUTH",
    )

    text = all_text(workbook(client_for(alex).get(XLSX)))

    for hidden in ("Mums pills", "mum@example.com", "SECRET-P256DH", "SECRET-AUTH", "pbkdf2"):
        assert hidden not in text
    assert "Mum" in text  # the care link shows the name only


def test_an_empty_account_still_gets_every_sheet(client_for, alex):
    wb = workbook(client_for(alex).get(XLSX))
    assert wb.sheetnames == SHEETS
    assert table(wb["Medications"]) == []


def test_as_json_is_the_default_and_unknown_formats_are_refused(client_for, alex):
    api = client_for(alex)
    assert api.get(f"{URL}?as=json")["Content-Disposition"].endswith('.json"')
    resp = api.get(f"{URL}?as=pdf")
    assert resp.status_code == 400
    assert "as" in resp.json()["error"]["fields"]


def test_both_formats_share_one_rate_limit(client_for, alex):
    api = client_for(alex)
    for i in range(5):
        assert api.get(XLSX if i % 2 else URL).status_code == 200
    assert api.get(XLSX).status_code == 429


def test_uploads_are_listed_as_metadata_only(client_for, alex, mum):
    mine = upload_services.create_upload(
        alex, "medicine_image", SimpleUploadedFile("pill.jpg", JPEG)
    )
    upload_services.create_upload(mum, "lab_result", SimpleUploadedFile("mums.jpg", JPEG))

    resp, body = export(alex, client_for)

    [u] = body["uploads"]
    assert u == {
        "id": mine.id,
        "kind": "medicine_image",
        "original_name": "pill.jpg",
        "content_type": "image/jpeg",
        "size": len(JPEG),
        "created_at": u["created_at"],
    }
    text = resp.content.decode()
    assert mine.stored_name not in text
    assert "mums.jpg" not in text


def test_the_uploads_sheet_has_metadata_only(client_for, alex):
    upload = upload_services.create_upload(
        alex, "medicine_image", SimpleUploadedFile("pill.jpg", JPEG)
    )

    wb = workbook(client_for(alex).get(XLSX))

    [row] = table(wb["Uploads"])
    assert (row["kind"], row["original_name"], row["size"]) == (
        "medicine_image",
        "pill.jpg",
        len(JPEG),
    )
    assert upload.stored_name not in all_text(wb)


def test_care_links_include_the_switches(client_for, make_link, alex, mum):
    make_link(alex, mum, share_lab_results=True)
    _, body = export(alex, client_for)
    [link] = body["care_links"]
    assert (
        link["share_medications"],
        link["share_appointments"],
        link["share_lab_results"],
        link["share_measurements"],
    ) == (True, True, True, False)
