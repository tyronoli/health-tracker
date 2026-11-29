import pytest
from django.test import RequestFactory

from apps.core.views import server_error

pytestmark = pytest.mark.django_db

NOT_FOUND = {"error": {"code": "not_found", "message": "Not found."}}
SERVER_ERROR = {
    "error": {
        "code": "server_error",
        "message": "Something went wrong on our side. Please try again.",
    }
}


# ---------- unknown API routes ----------


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/nope/"),
        ("post", "/api/nope/"),
        ("patch", "/api/nope/"),
        ("delete", "/api/nope/"),
        ("get", "/api/medications/abc/"),  # real prefix, but not a valid id
        ("get", "/api/medications"),  # missing trailing slash: no redirect, just 404
        ("get", "/api/push/nothing/here/"),
        ("get", "/api/"),
    ],
)
def test_an_unknown_api_route_is_a_json_404(client, method, path):
    resp = getattr(client, method)(path)
    assert resp.status_code == 404
    assert resp["Content-Type"].startswith("application/json")
    assert resp.json() == NOT_FOUND


def test_a_logged_in_user_gets_the_same_404(client_for, alex):
    resp = client_for(alex).get("/api/nope/")
    assert resp.status_code == 404
    assert resp.json() == NOT_FOUND


def test_an_unknown_post_is_404_not_a_csrf_error():
    from django.test import Client

    strict = Client(enforce_csrf_checks=True)  # no CSRF token on purpose
    resp = strict.post("/api/nope/", {})
    assert resp.status_code == 404
    assert resp.json() == NOT_FOUND


def test_real_routes_are_not_swallowed_by_the_catch_all(client_for, alex):
    api = client_for(alex)
    assert api.get("/api/auth/me/").status_code == 200
    assert (
        api.put("/api/auth/me/", {}, format="json").status_code == 405
    )  # real route, wrong method


def test_pages_outside_the_api_keep_their_html_404(client):
    resp = client.get("/definitely-not-a-page/")
    assert resp.status_code == 404
    assert "text/html" in resp["Content-Type"]


# ---------- crashes ----------


def test_a_crash_inside_the_api_is_a_json_500_without_details(client_for, alex, monkeypatch):
    def boom(self, request):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr("apps.care.views.ProfileListView.get", boom)
    api = client_for(alex)
    api.raise_request_exception = False  # let the test see the 500 instead of re-raising it

    resp = api.get("/api/profiles/")

    assert resp.status_code == 500
    assert resp.json() == SERVER_ERROR
    assert "secret" not in resp.content.decode()


def test_a_crash_outside_the_api_keeps_djangos_page():
    request = RequestFactory().get("/admin/")
    resp = server_error(request)
    assert resp.status_code == 500
    assert "application/json" not in resp["Content-Type"]


def test_the_json_500_is_used_for_api_paths():
    resp = server_error(RequestFactory().get("/api/anything/"))
    assert resp.status_code == 500
    assert resp["Content-Type"].startswith("application/json")
