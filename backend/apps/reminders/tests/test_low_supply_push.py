import json
from datetime import UTC, datetime

import pytest

from apps.accounts.models import NotificationSettings
from apps.medications.models import Medication
from apps.reminders import push_services, services, tasks
from apps.reminders.models import LowSupplyAlert

pytestmark = pytest.mark.django_db


def utc(*args):
    return datetime(*args, tzinfo=UTC)


RAISED = utc(2026, 11, 17, 8, 0)
NOW = utc(2026, 11, 17, 8, 5)


@pytest.fixture
def low_med(alex, make_medication):
    return make_medication(
        alex,
        name="Metformin",
        dosage="500 mg",
        pills_remaining=10,
        refill_threshold=10,
        low_supply_alert_raised_at=RAISED,
    )


def test_pushes_one_message_for_a_crossing(
    low_med, alex, make_schedule, make_subscription, push_outbox
):
    make_subscription(alex)
    make_schedule(low_med, pills_per_dose=1)

    assert push_services.send_low_supply_push(NOW) == 1

    message = json.loads(push_outbox[0]["data"])
    assert message["title"] == "Metformin is running low"
    assert message["body"] == "Metformin 500 mg: 10 pills left (about 10 days)"
    assert message["url"] == "/medications"


def test_never_pushes_the_same_crossing_twice(low_med, alex, make_subscription, push_outbox):
    make_subscription(alex)
    assert push_services.send_low_supply_push(NOW) == 1
    assert push_services.send_low_supply_push(NOW) == 0
    assert len(push_outbox) == 1
    assert LowSupplyAlert.objects.get().push_sent_at is not None


def test_a_new_crossing_after_a_refill_pushes_again(low_med, alex, make_subscription, push_outbox):
    make_subscription(alex)
    assert push_services.send_low_supply_push(NOW) == 1

    Medication.objects.filter(pk=low_med.pk).update(
        pills_remaining=40, low_supply_alert_raised_at=None
    )
    assert push_services.send_low_supply_push(NOW) == 0

    Medication.objects.filter(pk=low_med.pk).update(
        pills_remaining=9, low_supply_alert_raised_at=utc(2026, 11, 20, 8, 0)
    )
    assert push_services.send_low_supply_push(utc(2026, 11, 20, 8, 5)) == 1
    assert len(push_outbox) == 2


def test_email_and_push_are_claimed_separately(
    low_med, alex, make_subscription, push_outbox, mailoutbox
):
    make_subscription(alex)
    assert services.send_low_supply_alerts(NOW) == 1
    assert push_services.send_low_supply_push(NOW) == 1
    row = LowSupplyAlert.objects.get()
    assert row.email_sent_at is not None and row.push_sent_at is not None


def test_stopped_medications_are_ignored(low_med, alex, make_subscription, push_outbox):
    make_subscription(alex)
    Medication.objects.filter(pk=low_med.pk).update(active=False)
    assert push_services.send_low_supply_push(NOW) == 0
    assert LowSupplyAlert.objects.count() == 0


def test_respects_the_push_switch_and_claims_nothing(low_med, alex, make_subscription, push_outbox):
    NotificationSettings.objects.create(user=alex, push_enabled=False)
    make_subscription(alex)
    assert push_services.send_low_supply_push(NOW) == 0
    assert LowSupplyAlert.objects.count() == 0


def test_only_the_owners_devices_are_used(
    alex, mum, make_link, make_medication, make_subscription, push_outbox
):
    make_link(alex, mum, status="active", permission="edit")
    make_subscription(alex)  # the caregiver's device
    mums_device = make_subscription(mum)
    make_medication(mum, name="Mums pills", pills_remaining=2, low_supply_alert_raised_at=RAISED)

    assert push_services.send_low_supply_push(NOW) == 1

    assert [c["subscription_info"]["endpoint"] for c in push_outbox] == [mums_device.endpoint]


def test_several_medications_share_one_push(alex, make_medication, make_subscription, push_outbox):
    make_subscription(alex)
    make_medication(alex, name="Aspirin", pills_remaining=1, low_supply_alert_raised_at=RAISED)
    make_medication(alex, name="Zinc", pills_remaining=1, low_supply_alert_raised_at=RAISED)

    assert push_services.send_low_supply_push(NOW) == 1

    message = json.loads(push_outbox[0]["data"])
    assert message["title"] == "2 medications are running low"
    assert "Aspirin" in message["body"] and "Zinc" in message["body"]


def test_the_task_uses_the_current_time(low_med, alex, make_subscription, freeze_now, push_outbox):
    make_subscription(alex)
    freeze_now(NOW)
    assert tasks.send_low_supply_push() == 1
