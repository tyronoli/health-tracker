import importlib.util
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured

SETTINGS_FILE = Path(__file__).resolve().parents[3] / "config" / "settings.py"
GOOD_KEY = "k" * 60
OPTIONAL = [
    "DJANGO_ALLOWED_HOSTS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_BEHIND_PROXY",
    "DJANGO_SSL_REDIRECT",
    "DJANGO_HSTS_SECONDS",
    "UPLOAD_ROOT",
    "UPLOAD_MAX_BYTES",
    "UPLOAD_QUOTA_BYTES",
]


def load(monkeypatch, **env):
    """Run settings.py again with exactly these environment variables."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)  # ignore the real .env
    for name in OPTIONAL:
        monkeypatch.delenv(name, raising=False)
    base = {
        "DJANGO_SECRET_KEY": GOOD_KEY,
        "DJANGO_DEBUG": "false",
        "DB_NAME": "t",
        "DB_USER": "t",
        "DB_PASSWORD": "t",
    }
    for name, value in {**base, **env}.items():
        monkeypatch.setenv(name, value)
    spec = importlib.util.spec_from_file_location("settings_under_test", SETTINGS_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------- production defaults ----------


def test_production_is_secure_by_default(monkeypatch):
    s = load(monkeypatch)
    assert s.DEBUG is False
    assert s.SESSION_COOKIE_SECURE is True
    assert s.CSRF_COOKIE_SECURE is True
    assert s.SECURE_SSL_REDIRECT is True
    assert s.SECURE_HSTS_SECONDS == 3600
    assert s.SESSION_COOKIE_HTTPONLY is True
    assert s.SESSION_COOKIE_SAMESITE == "Lax"
    assert s.CSRF_COOKIE_SAMESITE == "Lax"


def test_the_csrf_cookie_stays_readable_by_the_frontend(monkeypatch):
    assert load(monkeypatch).CSRF_COOKIE_HTTPONLY is False


def test_a_missing_or_mistyped_debug_value_means_off(monkeypatch):
    assert load(monkeypatch, DJANGO_DEBUG="ture").DEBUG is False
    assert load(monkeypatch, DJANGO_DEBUG="").DEBUG is False


def test_debug_mode_keeps_local_development_easy(monkeypatch):
    s = load(monkeypatch, DJANGO_DEBUG="true", DJANGO_SECRET_KEY="change-me")
    assert s.DEBUG is True
    # In debug mode these are simply not set, so Django's defaults apply (off).
    assert getattr(s, "SESSION_COOKIE_SECURE", False) is False
    assert getattr(s, "CSRF_COOKIE_SECURE", False) is False
    assert getattr(s, "SECURE_SSL_REDIRECT", False) is False
    assert getattr(s, "SECURE_HSTS_SECONDS", 0) == 0
    assert "http://localhost:5173" in s.CSRF_TRUSTED_ORIGINS
    assert s.ALLOWED_HOSTS == ["localhost", "127.0.0.1"]


# ---------- secret key ----------


@pytest.mark.parametrize(
    "key", ["change-me", "change-me-please-change-me-please-change-me", "short", ""]
)
def test_production_refuses_a_weak_secret_key(monkeypatch, key):
    with pytest.raises(ImproperlyConfigured):
        load(monkeypatch, DJANGO_SECRET_KEY=key)


# ---------- hosts and origins ----------


def test_allowed_hosts_come_from_the_environment(monkeypatch):
    s = load(monkeypatch, DJANGO_ALLOWED_HOSTS="health.example.com, www.example.com,,")
    assert s.ALLOWED_HOSTS == ["health.example.com", "www.example.com"]


def test_production_hosts_default_to_localhost_only(monkeypatch):
    assert load(monkeypatch).ALLOWED_HOSTS == ["localhost", "127.0.0.1"]


def test_csrf_origins_come_from_the_environment(monkeypatch):
    s = load(monkeypatch, DJANGO_CSRF_TRUSTED_ORIGINS="https://health.example.com")
    assert s.CSRF_TRUSTED_ORIGINS == ["https://health.example.com"]


def test_production_does_not_trust_the_dev_server(monkeypatch):
    assert load(monkeypatch).CSRF_TRUSTED_ORIGINS == []


# ---------- proxy, redirect, HSTS ----------


def test_the_proxy_header_is_trusted_only_when_asked(monkeypatch):
    assert getattr(load(monkeypatch), "SECURE_PROXY_SSL_HEADER", None) is None
    s = load(monkeypatch, DJANGO_BEHIND_PROXY="true")
    assert s.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")


def test_the_https_redirect_can_be_switched_off(monkeypatch):
    # For when nginx already does the redirect.
    assert load(monkeypatch, DJANGO_SSL_REDIRECT="false").SECURE_SSL_REDIRECT is False


def test_hsts_can_be_raised_once_https_works(monkeypatch):
    assert load(monkeypatch, DJANGO_HSTS_SECONDS="31536000").SECURE_HSTS_SECONDS == 31536000


# ---------- uploaded files ----------


def test_upload_settings_have_safe_defaults(monkeypatch):
    s = load(monkeypatch)
    assert s.UPLOAD_MAX_BYTES == 5 * 1024 * 1024
    assert s.UPLOAD_QUOTA_BYTES == 100 * 1024 * 1024
    assert s.UPLOAD_ROOT.name == "private_uploads"
    assert not str(s.UPLOAD_ROOT).startswith(str(s.STATIC_ROOT))  # never in a public folder


def test_upload_settings_come_from_the_environment(monkeypatch, tmp_path):
    s = load(
        monkeypatch,
        UPLOAD_ROOT=str(tmp_path),
        UPLOAD_MAX_BYTES="1000",
        UPLOAD_QUOTA_BYTES="5000",
    )
    assert s.UPLOAD_ROOT == tmp_path
    assert (s.UPLOAD_MAX_BYTES, s.UPLOAD_QUOTA_BYTES) == (1000, 5000)
