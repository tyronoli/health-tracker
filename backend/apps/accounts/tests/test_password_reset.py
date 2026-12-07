import re
from datetime import datetime, timedelta

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient

from apps.accounts.models import NotificationSettings, User
from apps.accounts.tasks import send_password_reset_email

pytestmark = pytest.mark.django_db

REQUEST = "/api/auth/password/reset/"
CONFIRM = "/api/auth/password/reset/confirm/"
OLD = "Tr0ub4dor&3-fake"
NEW = "N3w-Passw0rd-fake"


@pytest.fixture(autouse=True)
def inline_tasks(monkeypatch):
    """Run the email task right away. Tests never need Redis or a worker."""
    monkeypatch.setattr(
        send_password_reset_email, "delay", lambda user_id: send_password_reset_email(user_id)
    )


def ask(email, **extra):
    return APIClient().post(REQUEST, {"email": email}, format="json", **extra)


def link_from(mail):
    found = re.search(r"reset-password\?uid=(\S+?)&token=(\S+)", mail.body)
    assert found, "the mail has no reset link"
    return found.group(1), found.group(2)


def credentials(user):
    return urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)


def confirm(uid, token, password=NEW):
    body = {"uid": uid, "token": token, "new_password": password}
    return APIClient().post(CONFIRM, body, format="json")


# ---------- asking for a link ----------


def test_a_known_email_gets_one_mail_with_a_working_link(alex, mailoutbox):
    assert ask("alex@example.com").status_code == 204
    assert len(mailoutbox) == 1
    mail = mailoutbox[0]
    assert mail.to == ["alex@example.com"]
    assert "1 hour" in mail.body
    assert "ignore this" in mail.body.lower()
    uid, token = link_from(mail)
    assert confirm(uid, token).status_code == 204


def test_the_email_is_matched_ignoring_case_and_spaces(alex, mailoutbox):
    assert ask("  ALEX@Example.com ").status_code == 204
    assert len(mailoutbox) == 1


def test_an_unknown_email_gets_no_mail_and_an_identical_response(alex, mailoutbox):
    known = ask("alex@example.com")
    assert len(mailoutbox) == 1
    mailoutbox.clear()

    unknown = ask("nobody@example.com")

    assert mailoutbox == []
    assert known.status_code == unknown.status_code == 204
    assert known.content == unknown.content


def test_an_inactive_account_gets_no_mail(alex, mailoutbox):
    User.objects.filter(pk=alex.pk).update(is_active=False)
    assert ask("alex@example.com").status_code == 204
    assert mailoutbox == []


def test_the_reset_mail_ignores_the_reminder_email_switch(alex, mailoutbox):
    NotificationSettings.objects.create(user=alex, email_enabled=False)
    ask("alex@example.com")
    assert len(mailoutbox) == 1  # recovering an account is not a reminder


def test_a_bad_email_is_a_normal_400():
    resp = ask("not-an-email")
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"


def test_a_mail_failure_does_not_change_the_response(alex, mailoutbox, monkeypatch):
    ok = ask("alex@example.com")
    mailoutbox.clear()

    def boom(*args, **kwargs):
        raise OSError("mail server is down")

    monkeypatch.setattr("apps.accounts.emails.send_mail", boom)

    resp = ask("alex@example.com", REMOTE_ADDR="10.0.0.9")

    assert resp.status_code == 204
    assert resp.content == ok.content
    assert mailoutbox == []


def test_a_queue_failure_does_not_change_the_response(alex, mailoutbox, monkeypatch):
    def boom(user_id):
        raise ConnectionError("redis is down")

    monkeypatch.setattr(send_password_reset_email, "delay", boom)
    assert ask("alex@example.com").status_code == 204
    assert mailoutbox == []


# ---------- using the link ----------


def test_the_password_changes_and_login_works(alex):
    uid, token = credentials(alex)
    assert confirm(uid, token).status_code == 204
    alex.refresh_from_db()
    assert alex.check_password(NEW)
    assert not alex.check_password(OLD)
    login = APIClient().post(
        "/api/auth/login/", {"email": "alex@example.com", "password": NEW}, format="json"
    )
    assert login.status_code == 200


def test_a_link_works_only_once(alex):
    uid, token = credentials(alex)
    assert confirm(uid, token).status_code == 204
    again = confirm(uid, token, password="An0ther-Passw0rd-fake")
    assert again.status_code == 400
    alex.refresh_from_db()
    assert alex.check_password(NEW)  # the second attempt changed nothing


def test_an_expired_link_is_refused(alex, monkeypatch):
    uid, token = credentials(alex)
    later = datetime.now() + timedelta(hours=2)
    monkeypatch.setattr(default_token_generator, "_now", lambda: later)
    resp = confirm(uid, token)
    assert resp.status_code == 400
    assert "token" in resp.json()["error"]["fields"]
    alex.refresh_from_db()
    assert alex.check_password(OLD)


def test_all_existing_sessions_are_logged_out(client_for, alex):
    session = client_for(alex)
    assert session.get("/api/auth/me/").status_code == 200
    uid, token = credentials(alex)
    confirm(uid, token)
    assert session.get("/api/auth/me/").status_code == 401


def test_one_users_token_cannot_reset_another_user(alex, mum):
    _, alex_token = credentials(alex)
    mum_uid, _ = credentials(mum)
    resp = confirm(mum_uid, alex_token)
    assert resp.status_code == 400
    mum.refresh_from_db()
    assert mum.check_password(OLD)


@pytest.mark.parametrize("uid", ["!!!", "", "999999", "bm90LWEtbnVtYmVy"])
def test_a_broken_or_unknown_uid_is_refused(alex, uid):
    _, token = credentials(alex)
    resp = confirm(uid, token)
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"


def test_an_inactive_account_cannot_be_reset(alex):
    uid, token = credentials(alex)
    User.objects.filter(pk=alex.pk).update(is_active=False)
    assert confirm(uid, token).status_code == 400


@pytest.mark.parametrize("weak", ["short", "12345678", "password", "alex@example.com"])
def test_a_weak_new_password_is_refused_and_the_link_stays_valid(alex, weak):
    uid, token = credentials(alex)
    resp = confirm(uid, token, password=weak)
    assert resp.status_code == 400
    assert "new_password" in resp.json()["error"]["fields"]
    alex.refresh_from_db()
    assert alex.check_password(OLD)
    assert confirm(uid, token).status_code == 204  # the user can try again


@pytest.mark.parametrize("missing", ["uid", "token", "new_password"])
def test_all_fields_are_required(alex, missing):
    uid, token = credentials(alex)
    body = {"uid": uid, "token": token, "new_password": NEW}
    del body[missing]
    resp = APIClient().post(CONFIRM, body, format="json")
    assert resp.status_code == 400
    assert missing in resp.json()["error"]["fields"]


def test_only_post_is_allowed(client):
    assert APIClient().get(REQUEST).status_code == 405
    assert APIClient().get(CONFIRM).status_code == 405


# ---------- rate limits ----------


def test_requests_are_limited_per_ip(alex):
    for i in range(5):
        assert ask(f"user{i}@example.com", REMOTE_ADDR="10.1.0.1").status_code == 204
    resp = ask("user9@example.com", REMOTE_ADDR="10.1.0.1")
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"


def test_requests_are_limited_per_email_even_when_it_does_not_exist(mailoutbox):
    for i in range(3):
        assert ask("ghost@example.com", REMOTE_ADDR=f"10.2.0.{i}").status_code == 204
    assert ask("ghost@example.com", REMOTE_ADDR="10.2.0.99").status_code == 429


def test_a_known_email_cannot_be_mail_bombed(alex, mailoutbox):
    for i in range(6):
        ask("alex@example.com", REMOTE_ADDR=f"10.3.0.{i}")
    assert len(mailoutbox) == 3


def test_confirming_is_limited_per_ip(alex):
    for _ in range(10):
        assert confirm("!!!", "x").status_code == 400
    resp = confirm("!!!", "x")
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"
