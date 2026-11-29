import pytest


@pytest.fixture
def freeze_now(monkeypatch):
    """Freeze 'now' for code that asks appointments.services.current_time()."""

    def _freeze(value):
        monkeypatch.setattr("apps.appointments.services.current_time", lambda: value)

    return _freeze
