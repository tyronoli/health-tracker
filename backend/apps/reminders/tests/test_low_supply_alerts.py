from datetime import UTC, datetime, time

import pytest

from apps.accounts.models import NotificationSettings
from apps.medications.models import Medication
from apps.reminders import services, tasks
from apps.reminders.models import LowSupplyAlert

pytestmark = pytest.mark.django_db


def utc(*args):
    return datetime(*args, tzinfo=UTC)


RAISED = utc(2026, 11, 17, 8, 0)
NOW = utc(2026, 11, 17, 8, 5)


@pytest.fixture
def low_med(alex, make_medication):
    """Alex's Metformin, already across its threshold, with the marker set."""
    return make_medication(
        alex,
        name="Metformin",
        dosage="500 mg",
        pills_remaining=10,
        refill_threshold=10,
        low_supply_alert_raised_at=RAISED,
    )


# ---------- the basics ----------


def test_sends_one_email_for_a_crossing(low_med, make_schedule, mailoutbox):
    make_schedule(low_med, pills_per_dose=1)  # once a day: 10 pills last 10 days
    assert services.send_low_supply_alerts(NOW) == 1
    assert len(mailoutbox) == 1
    email = mailoutbox[0]
    assert email.to == ["alex@example.com"]
    assert email.subject == "Metformin is running low"
    assert "Metformin 500 mg" in email.body
    assert "10 pills left" in email.body
    assert "about 10 days" in email.body
    assert "not medical advice" in email.body


def test_without_a_schedule_there_is_no_days_estimate(low_med, mailoutbox):
    services.send_low_supply_alerts(NOW)
    assert "10 pills left" in mailoutbox[0].body
    assert "about" not in mailoutbox[0].body


def test_never_sends_the_same_crossing_twice(low_med, mailoutbox):
    assert services.send_low_supply_alerts(NOW) == 1
    assert services.send_low_supply_alerts(NOW) == 0
    assert len(mailoutbox) == 1
    assert LowSupplyAlert.objects.get().email_sent_at is not None


def test_a_new_crossing_after_a_refill_emails_again(low_med, mailoutbox):
    assert services.send_low_supply_alerts(NOW) == 1

    # Refilled above the threshold: the marker is cleared, so nothing is due.
    Medication.objects.filter(pk=low_med.pk).update(
        pills_remaining=40, low_supply_alert_raised_at=None
    )
    assert services.send_low_supply_alerts(NOW) == 0

    # Dropped below again: a new crossing has a new raised_at.
    Medication.objects.filter(pk=low_med.pk).update(
        pills_remaining=9, low_supply_alert_raised_at=utc(2026, 11, 20, 8, 0)
    )
    assert services.send_low_supply_alerts(utc(2026, 11, 20, 8, 5)) == 1

    assert len(mailoutbox) == 2
    assert LowSupplyAlert.objects.count() == 2


def test_taking_a_dose_across_the_threshold_leads_to_one_email(
    client_for, alex, make_medication, make_schedule, freeze_now, mailoutbox
):
    freeze_now(NOW)
    med = make_medication(alex, pills_remaining=11, refill_threshold=10)
    schedule = make_schedule(med, time_of_day=time(8, 0), pills_per_dose=1)
    resp = client_for(alex).post(
        "/api/doses/",
        {"schedule": schedule.id, "scheduled_for": "2026-11-17T08:00:00Z", "status": "taken"},
        format="json",
    )
    assert resp.status_code == 201

    assert services.send_low_supply_alerts(NOW) == 1
    assert services.send_low_supply_alerts(NOW) == 0
    assert len(mailoutbox) == 1


# ---------- what is skipped ----------


def test_a_medication_that_is_not_low_is_ignored(alex, make_medication, mailoutbox):
    make_medication(alex, pills_remaining=30, refill_threshold=10)  # no marker
    assert services.send_low_supply_alerts(NOW) == 0
    assert mailoutbox == []


def test_stopped_medications_are_ignored(low_med, mailoutbox):
    Medication.objects.filter(pk=low_med.pk).update(active=False)
    assert services.send_low_supply_alerts(NOW) == 0
    assert LowSupplyAlert.objects.count() == 0


def test_respects_the_email_switch_and_claims_nothing(alex, low_med, mailoutbox):
    NotificationSettings.objects.create(user=alex, email_enabled=False)
    assert services.send_low_supply_alerts(NOW) == 0
    assert mailoutbox == []
    assert LowSupplyAlert.objects.count() == 0


# ---------- who gets it ----------


def test_only_the_owner_is_emailed(alex, mum, make_link, make_medication, mailoutbox):
    make_link(alex, mum, status="active", permission="edit")
    make_medication(mum, name="Mums pills", pills_remaining=2, low_supply_alert_raised_at=RAISED)

    assert services.send_low_supply_alerts(NOW) == 1

    assert [m.to for m in mailoutbox] == [["mum@example.com"]]
    assert "Mums pills" in mailoutbox[0].body


def test_several_medications_of_one_owner_share_one_email(alex, make_medication, mailoutbox):
    make_medication(alex, name="Aspirin", pills_remaining=1, low_supply_alert_raised_at=RAISED)
    make_medication(alex, name="Zinc", pills_remaining=1, low_supply_alert_raised_at=RAISED)

    assert services.send_low_supply_alerts(NOW) == 1

    assert len(mailoutbox) == 1
    assert mailoutbox[0].subject == "2 medications are running low"
    assert "Aspirin" in mailoutbox[0].body and "Zinc" in mailoutbox[0].body
    assert "1 pill left" in mailoutbox[0].body


# ---------- failure and retry ----------


def test_a_failed_send_is_retried_on_the_next_run(low_med, mailoutbox, monkeypatch):
    real_send = services.send_mail
    calls = {"count": 0}

    def flaky(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise OSError("mail server is down")
        return real_send(*args, **kwargs)

    monkeypatch.setattr(services, "send_mail", flaky)

    assert services.send_low_supply_alerts(NOW) == 0
    assert LowSupplyAlert.objects.get().email_sent_at is None  # the claim was released

    assert services.send_low_supply_alerts(NOW) == 1
    assert len(mailoutbox) == 1


# ---------- the Celery task ----------


def test_the_task_uses_the_current_time(low_med, freeze_now, mailoutbox):
    freeze_now(NOW)
    assert tasks.send_low_supply_alerts() == 1
