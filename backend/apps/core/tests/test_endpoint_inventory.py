import re

from django.urls import URLResolver, get_resolver

from apps.core.views import api_not_found

from .audit_table import ENDPOINTS


def _walk(patterns, prefix=""):
    """Yield (route, view function) for every URL, following include() into sub-lists."""
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from _walk(pattern.url_patterns, route)
        else:
            yield route, pattern.callback


def _normalise(route):
    """'api/^medications/(?P<pk>[0-9]+)/$' and 'api/push/<int:pk>/' both become '.../{id}/'."""
    route = route.replace("^", "").replace("$", "")
    route = re.sub(r"\(\?P<\w+>[^)]*\)", "{id}", route)
    return re.sub(r"<\w+:\w+>", "{id}", route)


def _methods(callback):
    """The HTTP methods a view really answers (HEAD and OPTIONS are automatic, so skipped)."""
    view_class = getattr(callback, "cls", None) or callback.view_class
    actions = getattr(callback, "actions", None)  # only viewsets have this
    if actions is not None:
        names = set(actions)
    else:
        names = {name for name in view_class.http_method_names if hasattr(view_class, name)}
    allowed = {name for name in names if name in view_class.http_method_names}
    return {name.upper() for name in allowed} - {"HEAD", "OPTIONS"}


def _real_endpoints():
    found = set()
    for route, callback in _walk(get_resolver().url_patterns):
        if callback is api_not_found:  # the catch-all is not an endpoint
            continue
        if route.startswith("api/"):
            for method in _methods(callback):
                found.add((method, "/" + _normalise(route)))
    return found


def test_the_audit_table_has_no_duplicates():
    assert len(ENDPOINTS) == len(set(ENDPOINTS))


def test_the_audit_table_matches_the_real_routes():
    listed = set(ENDPOINTS)
    real = _real_endpoints()
    assert real - listed == set(), "Endpoints missing from audit_table.py: audit them!"
    assert listed - real == set(), "audit_table.py lists endpoints that do not exist"
