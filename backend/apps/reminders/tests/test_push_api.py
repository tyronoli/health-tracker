import pytest
from rest_framework.test import APIClient

from apps.accounts.models import NotificationSettings
from apps.reminders.models import PushSubscription

pytestmark = pytest.mark.django_db

VAPID = "/api/push/vapid-public-key/"
SUBS = "/api/push/subscriptions/"
TEST = "/api/push/test/"


def payload(endpoint="https://push.example.com/send/abc"):
    """The shape a browser's subscription.toJSON() produces."""
    return {
        "endpoint": endpoint,
        "expirationTime": None,
        "keys": {"p256dh": "BP256", "auth": "AUTH"},
    }


# ---------- the public key ----------


def test_the_public_key_is_served(client_for, alex, settings):
    settings.VAPID_PUBLIC_KEY = "BPublicKey"
    resp = client_for(alex).get(VAPID)
    assert resp.status_code == 200
    assert resp.json() == {"public_key": "BPublicKey"}


def test_without_keys_the_server_says_push_is_not_set_up(client_for, alex, settings):
    settings.VAPID_PUBLIC_KEY = ""
    resp = client_for(alex).get(VAPID)
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "push_not_configured"


# ---------- subscribe ----------


def test_subscribe_stores_the_device(client_for, alex):
    resp = client_for(alex).post(SUBS, payload(), format="json", HTTP_USER_AGENT="TestBrowser/1")
    assert resp.status_code == 201
    body = resp.json()
    assert body["endpoint"] == "https://push.example.com/send/abc"
    assert "p256dh" not in body and "auth" not in body  # keys are never echoed
    sub = PushSubscription.objects.get()
    assert (sub.user, sub.p256dh, sub.auth, sub.user_agent) == (
        alex,
        "BP256",
        "AUTH",
        "TestBrowser/1",
    )


def test_subscribing_twice_from_one_device_keeps_one_row(client_for, alex):
    api = client_for(alex)
    assert api.post(SUBS, payload(), format="json").status_code == 201
    again = {**payload(), "keys": {"p256dh": "NEWKEY", "auth": "NEWAUTH"}}
    assert api.post(SUBS, again, format="json").status_code == 200
    sub = PushSubscription.objects.get()
    assert (sub.p256dh, sub.auth) == ("NEWKEY", "NEWAUTH")


def test_a_device_moves_to_whoever_logs_in_on_it(client_for, alex, mum):
    client_for(alex).post(SUBS, payload(), format="json")
    client_for(mum).post(SUBS, payload(), format="json")
    assert PushSubscription.objects.get().user == mum


@pytest.mark.parametrize(
    "override",
    [
        {"endpoint": "http://push.example.com/send/abc"},  # not https
        {"endpoint": "not a url"},
        {"endpoint": ""},
        {"keys": {"p256dh": "x"}},
        {"keys": {}},
        {"keys": "nope"},
    ],
)
def test_subscribe_validates_input(client_for, alex, override):
    resp = client_for(alex).post(SUBS, {**payload(), **override}, format="json")
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"
    assert PushSubscription.objects.count() == 0


@pytest.mark.parametrize("missing", ["endpoint", "keys"])
def test_endpoint_and_keys_are_required(client_for, alex, missing):
    body = {k: v for k, v in payload().items() if k != missing}
    assert client_for(alex).post(SUBS, body, format="json").status_code == 400


# ---------- list and unsubscribe ----------


def test_list_shows_only_my_devices(client_for, alex, mum, make_subscription):
    mine = make_subscription(alex)
    make_subscription(mum)
    body = client_for(alex).get(SUBS).json()
    assert [s["id"] for s in body] == [mine.id]
    assert body[0]["endpoint"] == mine.endpoint


def test_a_caregiver_never_reaches_the_recipients_devices(
    client_for, make_link, alex, mum, make_subscription
):
    make_link(alex, mum, status="active", permission="edit")
    theirs = make_subscription(mum)
    api = client_for(alex)
    assert api.get(SUBS).json() == []
    assert api.delete(f"{SUBS}{theirs.id}/").status_code == 404
    assert PushSubscription.objects.filter(pk=theirs.pk).exists()


def test_unsubscribe_removes_my_device(client_for, alex, make_subscription):
    sub = make_subscription(alex)
    assert client_for(alex).delete(f"{SUBS}{sub.id}/").status_code == 204
    assert PushSubscription.objects.count() == 0


def test_someone_elses_subscription_looks_like_a_missing_one(
    client_for, alex, mum, make_subscription
):
    theirs = make_subscription(mum)
    api = client_for(alex)
    real = api.delete(f"{SUBS}{theirs.id}/")
    missing = api.delete(f"{SUBS}999999/")
    assert real.status_code == missing.status_code == 404
    assert real.json() == missing.json()


# ---------- the test notification ----------


def test_the_test_notification_goes_to_my_devices_only(
    client_for, alex, mum, make_subscription, push_outbox
):
    mine = make_subscription(alex)
    make_subscription(mum)

    resp = client_for(alex).post(TEST)

    assert resp.status_code == 200
    assert resp.json() == {"sent": 1}
    assert [c["subscription_info"]["endpoint"] for c in push_outbox] == [mine.endpoint]


def test_the_test_notification_ignores_the_push_switch(
    client_for, alex, make_subscription, push_outbox
):
    NotificationSettings.objects.create(user=alex, push_enabled=False)
    make_subscription(alex)
    assert client_for(alex).post(TEST).json() == {"sent": 1}


def test_the_test_notification_needs_a_device(client_for, alex, push_outbox):
    resp = client_for(alex).post(TEST)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "no_subscription"


def test_the_test_notification_needs_a_configured_server(client_for, alex, make_subscription):
    make_subscription(alex)
    resp = client_for(alex).post(TEST)
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "push_not_configured"


# ---------- authentication ----------


@pytest.mark.parametrize(
    "method,path",
    [("get", VAPID), ("get", SUBS), ("post", SUBS), ("delete", f"{SUBS}1/"), ("post", TEST)],
)
def test_everything_requires_login(method, path):
    assert getattr(APIClient(), method)(path).status_code == 401
