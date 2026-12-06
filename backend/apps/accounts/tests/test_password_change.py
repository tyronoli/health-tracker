import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

URL = "/api/auth/password/change/"
OLD = "Tr0ub4dor&3-fake"  # the password make_user gives everyone
NEW = "N3w-Passw0rd-fake"


def change(api, old=OLD, new=NEW):
    return api.post(URL, {"old_password": old, "new_password": new}, format="json")


def can_log_in(email, password):
    resp = APIClient().post(
        "/api/auth/login/", {"email": email, "password": password}, format="json"
    )
    return resp.status_code == 200


# ---------- the happy path ----------


def test_the_password_changes(client_for, alex):
    assert change(client_for(alex)).status_code == 204
    alex.refresh_from_db()
    assert alex.check_password(NEW)
    assert not alex.check_password(OLD)
    assert alex.password != NEW  # stored hashed, never as plain text


def test_login_works_with_the_new_password_only(client_for, alex):
    change(client_for(alex))
    assert can_log_in("alex@example.com", NEW)
    assert not can_log_in("alex@example.com", OLD)


def test_the_current_session_stays_logged_in(client_for, alex):
    api = client_for(alex)
    change(api)
    assert api.get("/api/auth/me/").status_code == 200


def test_other_sessions_are_logged_out(client_for, alex):
    this_device = client_for(alex)
    other_device = client_for(alex)
    assert other_device.get("/api/auth/me/").status_code == 200

    change(this_device)

    assert other_device.get("/api/auth/me/").status_code == 401


# ---------- refusals ----------


def test_a_wrong_old_password_is_refused(client_for, alex):
    resp = change(client_for(alex), old="not-my-password")
    assert resp.status_code == 400
    body = resp.json()["error"]
    assert body["code"] == "validation_error"
    assert "old_password" in body["fields"]
    alex.refresh_from_db()
    assert alex.check_password(OLD)  # nothing changed


@pytest.mark.parametrize("weak", ["short", "12345678", "password", "alex@example.com"])
def test_a_weak_new_password_is_refused(client_for, alex, weak):
    resp = change(client_for(alex), new=weak)
    assert resp.status_code == 400
    assert "new_password" in resp.json()["error"]["fields"]
    alex.refresh_from_db()
    assert alex.check_password(OLD)


def test_the_new_password_must_differ_from_the_old_one(client_for, alex):
    resp = change(client_for(alex), new=OLD)
    assert resp.status_code == 400
    assert "new_password" in resp.json()["error"]["fields"]


@pytest.mark.parametrize("missing", ["old_password", "new_password"])
def test_both_fields_are_required(client_for, alex, missing):
    body = {"old_password": OLD, "new_password": NEW}
    del body[missing]
    resp = client_for(alex).post(URL, body, format="json")
    assert resp.status_code == 400
    assert missing in resp.json()["error"]["fields"]


def test_it_only_allows_post(client_for, alex):
    api = client_for(alex)
    assert api.get(URL).status_code == 405
    assert api.patch(URL, {}, format="json").status_code == 405


# ---------- only my own password ----------


def test_it_only_ever_changes_the_callers_password(client_for, make_link, alex, mum):
    make_link(alex, mum, status="active", permission="edit")
    resp = client_for(alex).post(
        URL,
        {"old_password": OLD, "new_password": NEW, "user": mum.id, "email": mum.email},
        format="json",
    )
    assert resp.status_code == 204
    assert User.objects.get(pk=mum.pk).check_password(OLD)  # mum untouched


# ---------- rate limit ----------


def test_guessing_the_old_password_is_rate_limited(client_for, alex):
    api = client_for(alex)
    for _ in range(5):
        assert change(api, old="guess").status_code == 400
    resp = change(api, old="guess")
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"


def test_the_limit_is_per_user(client_for, alex, mum):
    api = client_for(alex)
    for _ in range(6):
        change(api, old="guess")
    assert change(client_for(mum)).status_code == 204
