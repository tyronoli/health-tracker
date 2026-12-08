import re

import pytest
from drf_spectacular.generators import SchemaGenerator

from .audit_table import ENDPOINTS

METHODS = {"get", "post", "put", "patch", "delete"}


def _normalise(path: str) -> str:
    """Parameter names differ ({id}, {pk}); only their position matters."""
    return re.sub(r"\{\w+\}", "{id}", path)


@pytest.fixture(scope="module")
def schema():
    return SchemaGenerator().get_schema(request=None, public=True)


def test_the_schema_is_generated(schema):
    assert schema["openapi"].startswith("3.")
    assert schema["info"]["title"] == "Health Tracker API"


def test_every_audited_endpoint_is_in_the_schema(schema):
    documented = {
        (method.upper(), _normalise(path))
        for path, operations in schema["paths"].items()
        for method in operations
        if method in METHODS
    }
    missing = [e for e in ENDPOINTS if (e[0], _normalise(e[1])) not in documented]
    assert missing == []


def test_the_schema_only_describes_the_api(schema):
    assert all(path.startswith("/api/") for path in schema["paths"])
