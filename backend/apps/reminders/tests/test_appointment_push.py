import json
from datetime import UTC, datetime, timedelta

import pytest

from apps.accounts.models import NotificationSettings
from apps.appointments.models import Appointment
from apps.reminders import push_services, services, tasks
from apps.reminders.models import AppointmentReminder

pytestmark = pytest.mark.django_db


def utc(*args):
    return datetime(*args, tzinfo=UTC)


START = utc(2026, 11, 26, 1, 30)  # 09:30 in Manila
LEAD = timedelta(hours=24)


def test_pushes_once_at_the_lead_time(alex, make_appointment, make_subscription, push_outbox):
    make_subscription(alex)
    make_appointment(alex, title="Chest X-ray", starts_at=START)

    assert push_services.send_appointment_push(START - LEAD) == 1

    message = json.loads(push_outbox[0]["data"])
    assert message["title"] == "Upcoming appointment: Chest X-ray"
    assert message["url"].startswith("/appointments/")


def test_the_body_uses_the_owners_timezone_and_details(
    make_user, make_appointment, make_subscription, push_outbox
):
    manila = make_user("manila@example.com", timezone="Asia/Manila")
    make_subscription(manila)
    make_appointment(
        manila, starts_at=START, provider_name="St. Luke's Imaging", location="Level 2"
    )

    push_services.send_appointment_push(START - timedelta(hours=3))

    body = json.loads(push_outbox[0]["data"])["body"]
    assert body == "Thursday 26 Nov, 09:30 · St. Luke's Imaging · Level 2"


def test_not_before_the_lead_time(alex, make_appointment, make_subscription, push_outbox):
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    assert push_services.send_appointment_push(START - LEAD - timedelta(minutes=1)) == 0


@pytest.mark.parametrize("minutes_after_start", [0, 1, 60])
def test_never_once_it_has_started(
    alex, make_appointment, make_subscription, push_outbox, minutes_after_start
):
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    assert push_services.send_appointment_push(START + timedelta(minutes=minutes_after_start)) == 0


@pytest.mark.parametrize("status", ["cancelled", "completed"])
def test_only_scheduled_appointments(
    alex, make_appointment, make_subscription, push_outbox, status
):
    make_subscription(alex)
    make_appointment(alex, starts_at=START, status=status)
    assert push_services.send_appointment_push(START - timedelta(hours=1)) == 0
    assert AppointmentReminder.objects.count() == 0


def test_never_the_same_push_twice(alex, make_appointment, make_subscription, push_outbox):
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    assert push_services.send_appointment_push(START - timedelta(hours=3)) == 1
    assert push_services.send_appointment_push(START - timedelta(hours=2)) == 0
    assert len(push_outbox) == 1
    assert AppointmentReminder.objects.get().push_sent_at is not None


def test_email_and_push_are_claimed_separately(
    alex, make_appointment, make_subscription, push_outbox, mailoutbox
):
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    now = START - timedelta(hours=3)

    assert services.send_appointment_reminders(now) == 1
    assert push_services.send_appointment_push(now) == 1

    row = AppointmentReminder.objects.get()
    assert row.email_sent_at is not None and row.push_sent_at is not None


def test_a_moved_appointment_gets_a_fresh_push(
    alex, make_appointment, make_subscription, push_outbox
):
    make_subscription(alex)
    appt = make_appointment(alex, starts_at=START)
    assert push_services.send_appointment_push(START - timedelta(hours=3)) == 1

    new_start = START + timedelta(days=3)
    Appointment.objects.filter(pk=appt.pk).update(starts_at=new_start)
    assert push_services.send_appointment_push(new_start - timedelta(hours=3)) == 1

    assert len(push_outbox) == 2


def test_respects_the_push_switch_and_claims_nothing(
    alex, make_appointment, make_subscription, push_outbox
):
    NotificationSettings.objects.create(user=alex, push_enabled=False)
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    assert push_services.send_appointment_push(START - timedelta(hours=3)) == 0
    assert AppointmentReminder.objects.count() == 0


def test_the_owners_own_lead_time_is_used(alex, make_appointment, make_subscription, push_outbox):
    NotificationSettings.objects.create(user=alex, appointment_reminder_minutes=60)
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    assert push_services.send_appointment_push(START - timedelta(hours=2)) == 0
    assert push_services.send_appointment_push(START - timedelta(hours=1)) == 1


def test_appointments_due_together_share_one_push(
    alex, make_appointment, make_subscription, push_outbox
):
    make_subscription(alex)
    make_appointment(alex, title="Blood test", starts_at=START)
    make_appointment(alex, title="Check-up", starts_at=START + timedelta(hours=2))

    assert push_services.send_appointment_push(START - timedelta(hours=3)) == 1

    message = json.loads(push_outbox[0]["data"])
    assert message["title"] == "2 appointments coming up"
    assert "Blood test" in message["body"] and "Check-up" in message["body"]
    assert message["url"] == "/appointments"


def test_a_caregivers_device_never_gets_the_recipients_appointment(
    alex, mum, make_link, make_appointment, make_subscription, push_outbox
):
    make_link(alex, mum, status="active", permission="edit")
    make_subscription(alex)  # only the caregiver has a device
    make_appointment(mum, starts_at=START)

    assert push_services.send_appointment_push(START - timedelta(hours=3)) == 0
    assert push_outbox == []


def test_the_task_uses_the_current_time(
    alex, make_appointment, make_subscription, freeze_now, push_outbox
):
    make_subscription(alex)
    make_appointment(alex, starts_at=START)
    freeze_now(START - timedelta(hours=3))
    assert tasks.send_appointment_push() == 1
