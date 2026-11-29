import itertools

import pytest


@pytest.fixture(autouse=True)
def no_vapid_keys_by_default(settings):
    """Tests must not depend on the developer's real .env. Push is off unless a test turns it on."""
    settings.VAPID_PUBLIC_KEY = ""
    settings.VAPID_PRIVATE_KEY = ""
    settings.VAPID_SUBJECT = "mailto:test@example.com"


@pytest.fixture
def freeze_now(monkeypatch):
    """Freeze 'now' for code that asks scheduling.current_time()."""

    def _freeze(value):
        monkeypatch.setattr("apps.medications.scheduling.current_time", lambda: value)

    return _freeze


@pytest.fixture
def push_outbox(monkeypatch, settings):
    """Turn push on with fake keys and record every call instead of contacting a push service."""
    settings.VAPID_PUBLIC_KEY = "test-public"
    settings.VAPID_PRIVATE_KEY = "test-private"
    settings.VAPID_SUBJECT = "mailto:test@example.com"
    sent: list[dict] = []

    def fake_webpush(**kwargs):
        sent.append(kwargs)

    monkeypatch.setattr("apps.reminders.push.webpush", fake_webpush)
    return sent


@pytest.fixture
def make_subscription(db):
    counter = itertools.count(1)

    def _make(user, **overrides):
        from apps.reminders.models import PushSubscription

        data = {
            "endpoint": f"https://push.example.com/send/{next(counter)}",
            "p256dh": "p256dh-key",
            "auth": "auth-secret",
        }
        data.update(overrides)
        return PushSubscription.objects.create(user=user, **data)

    return _make
