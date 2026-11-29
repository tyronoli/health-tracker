from datetime import UTC, datetime, timedelta

import pytest

from apps.accounts.models import NotificationSettings
from apps.appointments.models import Appointment
from apps.reminders import services, tasks
from apps.reminders.models import AppointmentReminder

pytestmark = pytest.mark.django_db


def utc(*args):
    return datetime(*args, tzinfo=UTC)


START = utc(2026, 11, 26, 1, 30)  # 09:30 in Manila, a Thursday
LEAD = timedelta(hours=24)  # the default lead time


# ---------- timing ----------


def test_sent_once_at_the_lead_time(alex, make_appointment, mailoutbox):
    make_appointment(alex, title="Chest X-ray", starts_at=START)
    assert services.send_appointment_reminders(START - LEAD) == 1
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["alex@example.com"]
    assert mailoutbox[0].subject == "Upcoming appointment: Chest X-ray"


def test_not_sent_before_the_lead_time(alex, make_appointment, mailoutbox):
    make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(START - LEAD - timedelta(minutes=1)) == 0
    assert mailoutbox == []


@pytest.mark.parametrize("minutes_after_start", [0, 1, 60])
def test_never_sent_once_it_has_started(alex, make_appointment, mailoutbox, minutes_after_start):
    make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(START + timedelta(minutes=minutes_after_start)) == 0
    assert mailoutbox == []


@pytest.mark.parametrize("status", ["cancelled", "completed"])
def test_only_scheduled_appointments_are_reminded(alex, make_appointment, mailoutbox, status):
    make_appointment(alex, starts_at=START, status=status)
    assert services.send_appointment_reminders(START - timedelta(hours=1)) == 0
    assert AppointmentReminder.objects.count() == 0


def test_never_sends_the_same_reminder_twice(alex, make_appointment, mailoutbox):
    make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 1
    assert services.send_appointment_reminders(START - timedelta(hours=3, minutes=-1)) == 0
    assert services.send_appointment_reminders(START - timedelta(minutes=5)) == 0
    assert len(mailoutbox) == 1
    assert AppointmentReminder.objects.get().email_sent_at is not None


def test_created_inside_the_window_is_reminded_once(alex, make_appointment, mailoutbox):
    now = START - timedelta(hours=2)  # already inside the 24 hour lead
    make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(now) == 1
    assert services.send_appointment_reminders(now + timedelta(minutes=1)) == 0
    assert len(mailoutbox) == 1


def test_a_moved_appointment_gets_a_fresh_reminder(alex, make_appointment, mailoutbox):
    appt = make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 1

    new_start = START + timedelta(days=3)
    Appointment.objects.filter(pk=appt.pk).update(starts_at=new_start)
    assert services.send_appointment_reminders(new_start - timedelta(hours=3)) == 1

    assert len(mailoutbox) == 2
    assert AppointmentReminder.objects.count() == 2


def test_the_owners_own_lead_time_is_used(alex, make_appointment, mailoutbox):
    NotificationSettings.objects.create(user=alex, appointment_reminder_minutes=60)
    make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(START - timedelta(hours=2)) == 0
    assert services.send_appointment_reminders(START - timedelta(hours=1)) == 1


# ---------- content ----------


def test_the_body_uses_the_owners_timezone_and_details(make_user, make_appointment, mailoutbox):
    manila = make_user("manila@example.com", display_name="Mia", timezone="Asia/Manila")
    make_appointment(
        manila,
        title="Chest X-ray",
        starts_at=START,
        provider_name="St. Luke's Imaging",
        location="Level 2",
        preparation="No food for 6 hours",
    )
    services.send_appointment_reminders(START - timedelta(hours=3))

    body = mailoutbox[0].body
    assert "Thursday 26 Nov, 09:30" in body
    assert "St. Luke's Imaging" in body
    assert "Level 2" in body
    assert "Preparation (from your clinic): No food for 6 hours" in body
    assert "Hi Mia" in body
    assert "not medical advice" in body


def test_a_newline_in_a_title_cannot_break_the_subject(alex, make_appointment, mailoutbox):
    make_appointment(alex, title="Dentist\nBcc: someone@example.com", starts_at=START)
    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 1
    assert "\n" not in mailoutbox[0].subject


def test_appointments_due_together_share_one_email(alex, make_appointment, mailoutbox):
    make_appointment(alex, title="Blood test", starts_at=START)
    make_appointment(alex, title="Check-up", starts_at=START + timedelta(hours=2))

    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 1

    assert len(mailoutbox) == 1
    assert mailoutbox[0].subject == "2 appointments coming up"
    assert "Blood test" in mailoutbox[0].body and "Check-up" in mailoutbox[0].body


# ---------- who gets it ----------


def test_respects_the_email_switch_and_claims_nothing(alex, make_appointment, mailoutbox):
    NotificationSettings.objects.create(user=alex, email_enabled=False)
    make_appointment(alex, starts_at=START)
    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 0
    assert mailoutbox == []
    assert AppointmentReminder.objects.count() == 0


def test_a_caregiver_gets_nothing_about_the_recipients_appointment(
    alex, mum, make_link, make_appointment, mailoutbox
):
    make_link(alex, mum, status="active", permission="edit")
    make_appointment(mum, starts_at=START)

    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 1

    assert [m.to for m in mailoutbox] == [["mum@example.com"]]


# ---------- failure and retry ----------


def test_a_failed_send_is_retried_on_the_next_run(alex, make_appointment, mailoutbox, monkeypatch):
    make_appointment(alex, starts_at=START)
    real_send = services.send_mail
    calls = {"count": 0}

    def flaky(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise OSError("mail server is down")
        return real_send(*args, **kwargs)

    monkeypatch.setattr(services, "send_mail", flaky)

    assert services.send_appointment_reminders(START - timedelta(hours=3)) == 0
    assert AppointmentReminder.objects.get().email_sent_at is None  # the claim was released

    assert services.send_appointment_reminders(START - timedelta(hours=3, minutes=-1)) == 1
    assert len(mailoutbox) == 1


# ---------- the Celery task ----------


def test_the_task_uses_the_current_time(alex, make_appointment, freeze_now, mailoutbox):
    make_appointment(alex, starts_at=START)
    freeze_now(START - timedelta(hours=3))
    assert tasks.send_appointment_reminders() == 1
