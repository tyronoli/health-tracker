from datetime import UTC, datetime

import pytest
from django.db import models
from rest_framework.test import APIClient

from apps.accounts.models import NotificationSettings, User
from apps.appointments.models import Appointment
from apps.care.models import CareLink
from apps.medications.models import DoseLog, Medication, Schedule
from apps.reminders.models import DoseReminder, PushSubscription

pytestmark = pytest.mark.django_db

URL = "/api/auth/me/"
PASSWORD = "Tr0ub4dor&3-fake"  # what make_user gives everyone
EIGHT = datetime(2026, 11, 17, 8, 0, tzinfo=UTC)


def delete_account(api, password=PASSWORD, **extra):
    return api.delete(URL, {"password": password, **extra}, format="json")


def fill_account(user, make_medication, make_schedule, make_dose_log):
    """Give a user one of everything they can own."""
    med = make_medication(user, name=f"{user.display_name} pills")
    schedule = make_schedule(med)
    make_dose_log(schedule, EIGHT, "taken")
    DoseReminder.objects.create(schedule=schedule, scheduled_for=EIGHT)
    Appointment.objects.create(owner=user, title=f"{user.display_name} scan", starts_at=EIGHT)
    NotificationSettings.objects.create(user=user, email_enabled=False)
    PushSubscription.objects.create(
        user=user, endpoint=f"https://push.example.com/{user.pk}", p256dh="p", auth="a"
    )


# ---------- the happy path ----------


def test_the_account_is_deleted(client_for, alex):
    assert delete_account(client_for(alex)).status_code == 204
    assert not User.objects.filter(pk=alex.pk).exists()


def test_everything_the_user_owns_is_deleted(
    client_for, alex, make_medication, make_schedule, make_dose_log
):
    fill_account(alex, make_medication, make_schedule, make_dose_log)

    delete_account(client_for(alex))

    for model in (
        Medication,
        Schedule,
        DoseLog,
        DoseReminder,
        Appointment,
        NotificationSettings,
        PushSubscription,
    ):
        assert model.objects.count() == 0, model.__name__


def test_their_care_links_go_in_both_roles(client_for, make_link, alex, mum, stranger):
    make_link(alex, mum, status="active", permission="edit")  # alex cares for mum
    make_link(stranger, alex, status="pending")  # a stranger asked to see alex

    delete_account(client_for(alex))

    assert CareLink.objects.count() == 0


# ---------- other people are untouched ----------


def test_other_peoples_data_survives(
    client_for, alex, mum, stranger, make_medication, make_schedule, make_dose_log
):
    fill_account(alex, make_medication, make_schedule, make_dose_log)
    fill_account(mum, make_medication, make_schedule, make_dose_log)
    fill_account(stranger, make_medication, make_schedule, make_dose_log)

    delete_account(client_for(alex))

    assert User.objects.filter(pk__in=[mum.pk, stranger.pk]).count() == 2
    assert Medication.objects.filter(owner=mum).count() == 1
    assert Medication.objects.filter(owner=stranger).count() == 1
    assert Appointment.objects.filter(owner=mum).count() == 1
    assert DoseLog.objects.count() == 2
    assert PushSubscription.objects.count() == 2


def test_a_caregiver_leaving_does_not_delete_the_recipients_data(
    client_for, make_link, make_medication, alex, mum
):
    make_link(alex, mum, status="active", permission="edit")
    make_medication(mum, name="Mums pills")

    delete_account(client_for(alex))

    assert User.objects.filter(pk=mum.pk).exists()
    assert Medication.objects.filter(owner=mum, name="Mums pills").exists()


def test_a_recipient_leaving_takes_their_data_and_the_caregivers_access(
    client_for, make_link, make_medication, alex, mum
):
    make_link(alex, mum, status="active", permission="edit")
    make_medication(mum, name="Mums pills")
    make_medication(alex, name="Alexs pills")

    delete_account(client_for(mum))

    assert User.objects.filter(pk=alex.pk).exists()
    assert not Medication.objects.filter(name="Mums pills").exists()
    assert Medication.objects.filter(name="Alexs pills").exists()
    assert CareLink.objects.count() == 0
    assert [p["user_id"] for p in client_for(alex).get("/api/profiles/").json()] == [alex.id]


def test_it_only_ever_deletes_the_caller(client_for, make_link, alex, mum):
    make_link(alex, mum, status="active", permission="edit")  # even with edit access
    resp = delete_account(client_for(alex), user=mum.id, email=mum.email, id=mum.id)
    assert resp.status_code == 204
    assert User.objects.filter(pk=mum.pk).exists()
    assert not User.objects.filter(pk=alex.pk).exists()


# ---------- sessions and the email address ----------


def test_the_current_session_ends(client_for, alex):
    api = client_for(alex)
    delete_account(api)
    assert api.get("/api/auth/me/").status_code == 401


def test_other_sessions_stop_working_too(client_for, alex):
    this_device = client_for(alex)
    other_device = client_for(alex)
    delete_account(this_device)
    assert other_device.get("/api/auth/me/").status_code == 401


def test_the_person_can_no_longer_log_in(client_for, alex):
    delete_account(client_for(alex))
    resp = APIClient().post(
        "/api/auth/login/", {"email": "alex@example.com", "password": PASSWORD}, format="json"
    )
    assert resp.status_code == 400


def test_the_email_can_be_registered_again_as_a_fresh_account(client_for, alex):
    delete_account(client_for(alex))
    resp = APIClient().post(
        "/api/auth/register/",
        {"email": "alex@example.com", "password": PASSWORD, "display_name": "Alex"},
        format="json",
    )
    assert resp.status_code == 201
    assert Medication.objects.count() == 0


# ---------- refusals ----------


def test_a_wrong_password_deletes_nothing(client_for, alex, make_medication):
    make_medication(alex)
    resp = delete_account(client_for(alex), password="not-my-password")
    assert resp.status_code == 400
    body = resp.json()["error"]
    assert body["code"] == "validation_error"
    assert "password" in body["fields"]
    assert User.objects.filter(pk=alex.pk).exists()
    assert Medication.objects.count() == 1


@pytest.mark.parametrize("body", [{}, {"password": ""}])
def test_the_password_is_required(client_for, alex, body):
    resp = client_for(alex).delete(URL, body, format="json")
    assert resp.status_code == 400
    assert User.objects.filter(pk=alex.pk).exists()


def test_it_requires_login():
    assert APIClient().delete(URL, {"password": PASSWORD}, format="json").status_code == 401


def test_guessing_the_password_is_rate_limited(client_for, alex):
    api = client_for(alex)
    for _ in range(5):
        assert delete_account(api, password="guess").status_code == 400
    resp = delete_account(api, password=PASSWORD)  # even the right one is blocked now
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"
    assert User.objects.filter(pk=alex.pk).exists()


def test_reading_and_updating_the_account_still_work(client_for, alex):
    api = client_for(alex)
    assert api.get(URL).status_code == 200
    assert api.patch(URL, {"display_name": "Al"}, format="json").status_code == 200
    assert api.put(URL, {}, format="json").status_code == 405


# ---------- the safety net ----------


def test_every_relation_to_user_cascades():
    """A model that points at User with PROTECT, SET_NULL... would break or leak on deletion.

    If this fails, you added a model with data about a person. Make its link to User
    CASCADE (or deal with it on purpose), and add it to accounts/export.py.
    """
    bad = [
        f"{rel.related_model.__name__}.{rel.field.name} ({rel.on_delete.__name__})"
        for rel in User._meta.related_objects
        if (rel.one_to_many or rel.one_to_one) and rel.on_delete is not models.CASCADE
    ]
    assert bad == []
