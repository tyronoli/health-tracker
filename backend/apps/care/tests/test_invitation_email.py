import pytest
from django.conf import settings

from apps.accounts.models import NotificationSettings
from apps.care.models import CareLink

pytestmark = pytest.mark.django_db

LINKS = "/api/care-links/"


def invite(api, email, permission="view"):
    return api.post(LINKS, {"email": email, "permission": permission}, format="json")


def test_a_known_email_gets_one_mail(client_for, alex, mum, mailoutbox):
    resp = invite(client_for(alex), "mum@example.com", "edit")
    assert resp.status_code == 201
    assert len(mailoutbox) == 1
    mail = mailoutbox[0]
    assert mail.to == ["mum@example.com"]
    assert "Alex" in mail.subject
    assert "can edit" in mail.body
    assert f"{settings.SITE_URL}/care" in mail.body
    assert "not medical advice" in mail.body


def test_a_view_request_says_view_only(client_for, alex, mum, mailoutbox):
    invite(client_for(alex), "mum@example.com", "view")
    assert "view only" in mailoutbox[0].body


def test_an_unknown_email_sends_nothing_and_the_response_is_identical(
    client_for, alex, mum, mailoutbox
):
    api = client_for(alex)
    known = invite(api, "mum@example.com")
    assert len(mailoutbox) == 1
    mailoutbox.clear()

    unknown = invite(api, "nobody@example.com")

    assert mailoutbox == []
    assert known.status_code == unknown.status_code == 201
    assert known.content == unknown.content


def test_a_mail_failure_still_returns_the_normal_response(
    client_for, alex, mum, mailoutbox, monkeypatch
):
    api = client_for(alex)
    ok = invite(api, "mum@example.com")
    CareLink.objects.all().delete()
    mailoutbox.clear()

    def boom(*args, **kwargs):
        raise OSError("mail server is down")

    monkeypatch.setattr("apps.care.emails.send_mail", boom)

    resp = invite(api, "mum@example.com")

    assert resp.status_code == 201
    assert resp.content == ok.content
    assert CareLink.objects.count() == 1
    assert mailoutbox == []


def test_respects_the_recipients_email_switch(client_for, alex, mum, mailoutbox):
    NotificationSettings.objects.create(user=mum, email_enabled=False)
    resp = invite(client_for(alex), "mum@example.com")
    assert resp.status_code == 201
    assert CareLink.objects.count() == 1  # the link is still created
    assert mailoutbox == []


def test_a_duplicate_invitation_sends_no_second_mail(client_for, alex, mum, mailoutbox):
    api = client_for(alex)
    assert invite(api, "mum@example.com").status_code == 201
    assert invite(api, "mum@example.com").status_code == 409
    assert len(mailoutbox) == 1
