import json
from datetime import UTC, date, datetime, time

import pytest
from pywebpush import WebPushException

from apps.accounts.models import NotificationSettings
from apps.reminders import push_services, services, tasks
from apps.reminders.models import DoseReminder

pytestmark = pytest.mark.django_db


def utc(*args):
    return datetime(*args, tzinfo=UTC)


NOW = utc(2026, 11, 17, 8, 0, 30)


@pytest.fixture
def daily_8am(alex, make_medication, make_schedule):
    med = make_medication(alex, name="Metformin", dosage="500 mg")
    return make_schedule(med, time_of_day=time(8, 0), start_date=date(2026, 11, 1))


def test_pushes_once_at_the_scheduled_time(daily_8am, alex, make_subscription, push_outbox):
    make_subscription(alex)

    assert push_services.send_dose_push(NOW) == 1

    assert len(push_outbox) == 1
    message = json.loads(push_outbox[0]["data"])
    assert message["title"] == "Time to take Metformin"
    assert "500 mg" in message["body"] and "08:00" in message["body"]
    assert message["url"] == "/"


def test_waits_for_the_scheduled_time(daily_8am, alex, make_subscription, push_outbox):
    make_subscription(alex)
    assert push_services.send_dose_push(utc(2026, 11, 17, 7, 59)) == 0
    assert push_outbox == []


def test_never_pushes_the_same_dose_twice(daily_8am, alex, make_subscription, push_outbox):
    make_subscription(alex)
    assert push_services.send_dose_push(NOW) == 1
    assert push_services.send_dose_push(utc(2026, 11, 17, 8, 1, 30)) == 0
    assert push_services.send_dose_push(utc(2026, 11, 17, 8, 5)) == 0
    assert len(push_outbox) == 1
    assert DoseReminder.objects.get().push_sent_at is not None


def test_every_device_gets_it_but_it_counts_once(daily_8am, alex, make_subscription, push_outbox):
    make_subscription(alex)
    make_subscription(alex)
    assert push_services.send_dose_push(NOW) == 1
    assert len(push_outbox) == 2


def test_doses_due_together_share_one_push(
    alex, make_medication, make_schedule, make_subscription, push_outbox
):
    make_subscription(alex)
    make_schedule(make_medication(alex, name="Metformin"), time_of_day=time(8, 0))
    make_schedule(make_medication(alex, name="Vitamin D"), time_of_day=time(8, 0))

    assert push_services.send_dose_push(NOW) == 1

    assert len(push_outbox) == 1
    message = json.loads(push_outbox[0]["data"])
    assert message["title"] == "Time to take 2 medications"
    assert "Metformin" in message["body"] and "Vitamin D" in message["body"]


# ---------- email and push are independent ----------


def test_email_and_push_are_claimed_separately(
    daily_8am, alex, make_subscription, push_outbox, mailoutbox
):
    make_subscription(alex)

    assert services.send_dose_reminders(NOW) == 1
    assert push_services.send_dose_push(NOW) == 1
    assert push_services.send_dose_push(NOW) == 0
    assert services.send_dose_reminders(NOW) == 0

    assert len(mailoutbox) == 1 and len(push_outbox) == 1
    row = DoseReminder.objects.get()
    assert row.email_sent_at is not None and row.push_sent_at is not None


def test_a_push_only_user_still_gets_reminded(
    daily_8am, alex, make_subscription, push_outbox, mailoutbox
):
    NotificationSettings.objects.create(user=alex, email_enabled=False, push_enabled=True)
    make_subscription(alex)

    assert services.send_dose_reminders(NOW) == 0
    assert push_services.send_dose_push(NOW) == 1
    assert mailoutbox == [] and len(push_outbox) == 1


def test_respects_the_push_switch_and_claims_nothing(
    daily_8am, alex, make_subscription, push_outbox
):
    NotificationSettings.objects.create(user=alex, push_enabled=False)
    make_subscription(alex)
    assert push_services.send_dose_push(NOW) == 0
    assert push_outbox == []
    assert DoseReminder.objects.count() == 0


def test_a_user_without_a_device_is_skipped_and_nothing_is_claimed(daily_8am, push_outbox):
    assert push_services.send_dose_push(NOW) == 0
    assert DoseReminder.objects.count() == 0


# ---------- what is skipped ----------


def test_skips_doses_that_are_already_logged(
    daily_8am, alex, make_subscription, make_dose_log, push_outbox
):
    make_subscription(alex)
    make_dose_log(daily_8am, utc(2026, 11, 17, 8, 0), "taken")
    assert push_services.send_dose_push(NOW) == 0


def test_ignores_stopped_medications_and_paused_schedules(
    alex, make_medication, make_schedule, make_subscription, push_outbox
):
    make_subscription(alex)
    make_schedule(make_medication(alex, name="Stopped", active=False))
    make_schedule(make_medication(alex, name="Paused"), active=False)
    assert push_services.send_dose_push(NOW) == 0


def test_everyone_gets_only_their_own_dose(
    alex, mum, make_medication, make_schedule, make_subscription, push_outbox
):
    make_subscription(alex)
    mums_device = make_subscription(mum)
    make_schedule(make_medication(mum, name="Mums pills"), time_of_day=time(8, 0))

    assert push_services.send_dose_push(NOW) == 1

    assert [c["subscription_info"]["endpoint"] for c in push_outbox] == [mums_device.endpoint]


# ---------- timezones ----------


def test_uses_the_owners_timezone(
    make_user, make_medication, make_schedule, make_subscription, push_outbox
):
    manila = make_user("manila@example.com", timezone="Asia/Manila")
    make_subscription(manila)
    make_schedule(make_medication(manila), time_of_day=time(8, 0), start_date=date(2026, 11, 1))

    assert push_services.send_dose_push(utc(2026, 11, 17, 0, 0, 30)) == 1  # 08:00 in Manila
    assert "08:00" in json.loads(push_outbox[0]["data"])["body"]
    assert push_services.send_dose_push(utc(2026, 11, 17, 8, 0, 30)) == 0  # 16:00 in Manila


def test_fires_once_each_day_across_a_daylight_saving_change(
    make_user, make_medication, make_schedule, make_subscription, push_outbox
):
    ny = make_user("ny@example.com", timezone="America/New_York")
    make_subscription(ny)
    make_schedule(make_medication(ny), time_of_day=time(8, 0), start_date=date(2026, 3, 1))

    moments = [
        utc(2026, 3, 7, 13, 0, 30),
        utc(2026, 3, 7, 14, 0),
        utc(2026, 3, 8, 12, 0, 30),
        utc(2026, 3, 8, 13, 0),  # the old winter-time hour: must NOT fire again
        utc(2026, 3, 9, 12, 0, 30),
    ]
    assert sum(push_services.send_dose_push(moment) for moment in moments) == 3


# ---------- failure and retry ----------


def test_a_failed_push_is_retried_on_the_next_run(
    daily_8am, alex, make_subscription, push_outbox, monkeypatch
):
    make_subscription(alex)
    calls = {"count": 0}

    class Response:
        status_code = 500

    def flaky(**kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise WebPushException("push service is down", response=Response())
        push_outbox.append(kwargs)

    monkeypatch.setattr("apps.reminders.push.webpush", flaky)

    assert push_services.send_dose_push(NOW) == 0
    assert DoseReminder.objects.get().push_sent_at is None  # the claim was released

    assert push_services.send_dose_push(utc(2026, 11, 17, 8, 1, 30)) == 1
    assert len(push_outbox) == 1


# ---------- the Celery task ----------


def test_the_task_uses_the_current_time(
    daily_8am, alex, make_subscription, freeze_now, push_outbox
):
    make_subscription(alex)
    freeze_now(NOW)
    assert tasks.send_dose_push() == 1
