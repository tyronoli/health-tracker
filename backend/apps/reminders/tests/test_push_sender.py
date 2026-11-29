import json

import pytest
from pywebpush import WebPushException

from apps.reminders import push
from apps.reminders.models import PushSubscription

pytestmark = pytest.mark.django_db


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code


def failing(status):
    def _raise(**kwargs):
        raise WebPushException("the push service said no", response=FakeResponse(status))

    return _raise


def test_sends_to_every_device_of_the_user(alex, make_subscription, push_outbox):
    make_subscription(alex)
    make_subscription(alex)

    assert push.send_to_user(alex, "Hello", "World", url="/care") == 2

    assert len(push_outbox) == 2
    assert json.loads(push_outbox[0]["data"]) == {"title": "Hello", "body": "World", "url": "/care"}


def test_passes_the_subscription_and_the_vapid_details(alex, make_subscription, push_outbox):
    sub = make_subscription(alex)
    push.send_to_user(alex, "Hello", "World")
    call = push_outbox[0]
    assert call["subscription_info"] == {
        "endpoint": sub.endpoint,
        "keys": {"p256dh": "p256dh-key", "auth": "auth-secret"},
    }
    assert call["vapid_private_key"] == "test-private"
    assert call["vapid_claims"] == {"sub": "mailto:test@example.com"}


def test_never_sends_to_someone_elses_devices(alex, mum, make_subscription, push_outbox):
    make_subscription(mum)
    assert push.send_to_user(alex, "Hello", "World") == 0
    assert push_outbox == []


def test_does_nothing_when_push_is_not_configured(alex, make_subscription, monkeypatch):
    make_subscription(alex)

    def boom(**kwargs):
        raise AssertionError("must not be called")

    monkeypatch.setattr("apps.reminders.push.webpush", boom)
    assert push.is_configured() is False
    assert push.send_to_user(alex, "Hello", "World") == 0


@pytest.mark.parametrize("status", [404, 410])
def test_a_subscription_the_push_service_reports_gone_is_removed(
    alex, make_subscription, push_outbox, monkeypatch, status
):
    make_subscription(alex)
    monkeypatch.setattr("apps.reminders.push.webpush", failing(status))

    assert push.send_to_user(alex, "Hello", "World") == 0

    assert PushSubscription.objects.count() == 0


def test_a_temporary_failure_keeps_the_subscription(
    alex, make_subscription, push_outbox, monkeypatch
):
    make_subscription(alex)
    monkeypatch.setattr("apps.reminders.push.webpush", failing(500))

    assert push.send_to_user(alex, "Hello", "World") == 0

    assert PushSubscription.objects.count() == 1


def test_one_dead_device_does_not_stop_the_others(
    alex, make_subscription, push_outbox, monkeypatch
):
    dead = make_subscription(alex)
    alive = make_subscription(alex)

    def flaky(**kwargs):
        if kwargs["subscription_info"]["endpoint"] == dead.endpoint:
            raise WebPushException("gone", response=FakeResponse(410))
        push_outbox.append(kwargs)

    monkeypatch.setattr("apps.reminders.push.webpush", flaky)

    assert push.send_to_user(alex, "Hello", "World") == 1

    assert [c["subscription_info"]["endpoint"] for c in push_outbox] == [alive.endpoint]
    assert list(PushSubscription.objects.values_list("pk", flat=True)) == [alive.pk]
