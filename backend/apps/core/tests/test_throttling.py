import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

LOGIN = "/api/auth/login/"
REGISTER = "/api/auth/register/"
LINKS = "/api/care-links/"


@pytest.fixture
def api():
    return APIClient()


def attempt_login(api, email, ip="10.0.0.1", **extra):
    body = {"email": email, "password": "wrong-password"}
    return api.post(LOGIN, body, format="json", REMOTE_ADDR=ip, **extra)


# ---------- login ----------


def test_login_is_limited_per_ip(api):
    for i in range(5):  # a different email each time, so only the IP limit can trigger
        assert attempt_login(api, f"user{i}@example.com").status_code == 400

    resp = attempt_login(api, "user5@example.com")

    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"
    assert resp.json()["error"]["message"].startswith("Too many requests")
    assert "Retry-After" in resp


def test_a_different_ip_is_not_affected(api):
    for i in range(5):
        attempt_login(api, f"user{i}@example.com", ip="10.0.0.1")
    assert attempt_login(api, "fresh@example.com", ip="10.0.2.2").status_code == 400


def test_login_is_limited_per_email_even_from_many_ips(api):
    for i in range(5):
        assert attempt_login(api, "victim@example.com", ip=f"10.0.1.{i}").status_code == 400
    resp = attempt_login(api, "victim@example.com", ip="10.0.1.99")
    assert resp.status_code == 429


def test_the_email_limit_ignores_case_and_spaces(api):
    variants = ["Victim@Example.com", " victim@example.com", "VICTIM@EXAMPLE.COM"]
    for i in range(5):
        attempt_login(api, variants[i % 3], ip=f"10.0.3.{i}")
    assert attempt_login(api, "victim@example.com", ip="10.0.3.99").status_code == 429


def test_a_forged_forwarded_header_does_not_dodge_the_limit(api):
    # NUM_PROXIES defaults to 0, so X-Forwarded-For is ignored.
    for i in range(5):
        attempt_login(api, f"u{i}@example.com", ip="10.0.4.4", HTTP_X_FORWARDED_FOR=f"1.1.1.{i}")
    resp = attempt_login(api, "u9@example.com", ip="10.0.4.4", HTTP_X_FORWARDED_FOR="1.1.1.99")
    assert resp.status_code == 429


def test_a_broken_body_is_still_a_normal_400(api):
    resp = api.post(LOGIN, "{not json", content_type="application/json")
    assert resp.status_code == 400


# ---------- register ----------


def test_register_is_limited_per_ip(api):
    for _ in range(5):
        assert api.post(REGISTER, {}, format="json", REMOTE_ADDR="10.0.5.5").status_code == 400
    resp = api.post(REGISTER, {}, format="json", REMOTE_ADDR="10.0.5.5")
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"
    assert api.post(REGISTER, {}, format="json", REMOTE_ADDR="10.0.5.6").status_code == 400


# ---------- invites ----------


def test_invites_are_limited_per_user(client_for, alex, mum):
    api = client_for(alex)
    for _ in range(10):
        resp = api.post(LINKS, {"email": "nobody@example.com"}, format="json")
        assert resp.status_code == 201

    resp = api.post(LINKS, {"email": "nobody@example.com"}, format="json")
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"

    # Reading the list is not an invite, and another user has their own allowance.
    assert api.get(LINKS).status_code == 200
    other = client_for(mum).post(LINKS, {"email": "nobody@example.com"}, format="json")
    assert other.status_code == 201


def test_other_endpoints_are_not_throttled(client_for, alex):
    api = client_for(alex)
    assert all(api.get("/api/profiles/").status_code == 200 for _ in range(20))
