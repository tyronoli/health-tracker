import io
from datetime import UTC, datetime

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.care.models import CareLink
from apps.core.management.commands.seed_demo import DEMO_EMAILS, DEMO_PASSWORD
from apps.medications.models import DoseLog, Medication, Schedule

pytestmark = pytest.mark.django_db

NOW = datetime(2026, 12, 7, 6, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def frozen_time(monkeypatch, settings):
    monkeypatch.setattr("apps.medications.scheduling.current_time", lambda: NOW)
    settings.DEBUG = True  # the command only runs in debug mode (pytest turns it off)


def seed(*args):
    out = io.StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


def demo(name):
    return User.objects.get(email=f"demo.{name}@example.com")


# ---------- what it creates ----------


def test_it_creates_the_demo_users_and_prints_the_password():
    output = seed()
    assert set(User.objects.values_list("email", flat=True)) == set(DEMO_EMAILS)
    assert DEMO_PASSWORD in output
    assert demo("mum").timezone == "Europe/London"
    assert demo("alex").timezone == "Asia/Manila"


def test_the_demo_users_can_log_in():
    seed()
    resp = APIClient().post(
        "/api/auth/login/",
        {"email": "demo.alex@example.com", "password": DEMO_PASSWORD},
        format="json",
    )
    assert resp.status_code == 200


def test_it_creates_medications_schedules_logs_and_appointments():
    seed()
    assert Medication.objects.count() == 5
    assert Schedule.objects.count() == 6
    assert DoseLog.objects.count() == 42  # 7 past days x 6 schedules
    assert set(DoseLog.objects.values_list("status", flat=True)) == {"taken", "skipped", "missed"}
    assert Appointment.objects.count() == 6
    assert Appointment.objects.filter(owner=demo("alex"), starts_at__gt=NOW).count() == 2
    assert Appointment.objects.filter(owner=demo("alex"), starts_at__lt=NOW).count() == 2


def test_one_medication_is_low_on_supply():
    seed()
    low = Medication.objects.filter(owner=demo("alex")).get(name="Atorvastatin")
    assert low.low_supply is True
    assert Medication.objects.filter(pills_remaining__gt=0).count() == 5


def test_the_care_links_give_alex_edit_on_mum_and_view_on_dad(client_for):
    seed()
    api = client_for(demo("alex"))
    profiles = {p["display_name"]: p["permission"] for p in api.get("/api/profiles/").json()}
    assert profiles == {"Alex (demo)": "edit", "Mum (demo)": "edit", "Dad (demo)": "view"}
    pending = CareLink.objects.get(status="pending")
    assert (pending.caregiver, pending.recipient) == (demo("dad"), demo("alex"))


def test_the_dose_history_is_visible_through_the_api(client_for):
    seed()
    body = client_for(demo("alex")).get("/api/doses/").json()
    assert body["count"] == 28  # alex has 4 schedules x 7 days


# ---------- repeating it ----------


def test_running_twice_changes_nothing_and_says_so():
    seed()
    output = seed()
    assert "already exist" in output
    assert User.objects.count() == 3
    assert Medication.objects.count() == 5
    assert DoseLog.objects.count() == 42


def test_reset_recreates_the_demo_data_without_duplicates():
    seed()
    first_ids = set(User.objects.values_list("pk", flat=True))
    seed("--reset")
    assert User.objects.count() == 3
    assert set(User.objects.values_list("pk", flat=True)) != first_ids
    assert Medication.objects.count() == 5
    assert DoseLog.objects.count() == 42
    assert CareLink.objects.count() == 3


def test_reset_never_touches_other_accounts(make_user, make_medication):
    real = make_user("real@example.com", display_name="Real")
    make_medication(real, name="Real pills")
    seed()
    seed("--reset")
    assert User.objects.filter(pk=real.pk).exists()
    assert Medication.objects.filter(owner=real, name="Real pills").exists()


# ---------- the safety guard ----------


def test_it_refuses_to_run_when_debug_is_off(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        seed()
    assert User.objects.count() == 0


def test_force_overrides_the_guard(settings):
    settings.DEBUG = False
    seed("--force")
    assert User.objects.count() == 3
