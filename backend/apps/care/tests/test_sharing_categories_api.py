import pytest

from apps.care.models import CareLink

pytestmark = pytest.mark.django_db

LINKS = "/api/care-links/"
PROFILES = "/api/profiles/"


def detail(link):
    return f"{LINKS}{link.id}/"


def patch(api, link, body):
    return api.patch(detail(link), body, format="json")


def shares_of(link):
    link.refresh_from_db()
    return {
        "medications": link.share_medications,
        "appointments": link.share_appointments,
        "lab_results": link.share_lab_results,
        "measurements": link.share_measurements,
    }


# ---------- reading ----------


def test_a_link_reports_its_switches(client_for, make_link, alex, mum):
    make_link(alex, mum)
    item = client_for(mum).get(LINKS).json()["results"][0]
    assert item["shares"] == {
        "medications": True,
        "appointments": True,
        "lab_results": False,
        "measurements": False,
    }


def test_profiles_report_the_switches(client_for, make_link, alex, mum):
    make_link(alex, mum, share_appointments=False, share_lab_results=True)
    mine, hers = client_for(alex).get(PROFILES).json()
    assert mine["shares"] == {
        "medications": True,
        "appointments": True,
        "lab_results": True,
        "measurements": True,
    }
    assert hers["shares"] == {
        "medications": True,
        "appointments": False,
        "lab_results": True,
        "measurements": False,
    }


def test_a_recipient_with_everything_off_is_still_listed(client_for, make_link, alex, mum):
    make_link(
        alex,
        mum,
        share_medications=False,
        share_appointments=False,
        share_lab_results=False,
        share_measurements=False,
    )
    assert [p["user_id"] for p in client_for(alex).get(PROFILES).json()] == [alex.id, mum.id]


# ---------- changing ----------


def test_the_recipient_changes_switches(client_for, make_link, alex, mum):
    link = make_link(alex, mum)
    resp = patch(client_for(mum), link, {"shares": {"medications": False, "lab_results": True}})
    assert resp.status_code == 200
    assert resp.json()["shares"] == {
        "medications": False,
        "appointments": True,
        "lab_results": True,
        "measurements": False,
    }
    assert shares_of(link)["medications"] is False


def test_only_the_named_switches_change(client_for, make_link, alex, mum):
    link = make_link(alex, mum)
    patch(client_for(mum), link, {"shares": {"measurements": True}})
    assert shares_of(link) == {
        "medications": True,
        "appointments": True,
        "lab_results": False,
        "measurements": True,
    }


def test_permission_and_switches_can_change_together(client_for, make_link, alex, mum):
    link = make_link(alex, mum, permission="view")
    resp = patch(client_for(mum), link, {"permission": "edit", "shares": {"appointments": False}})
    assert resp.status_code == 200
    link.refresh_from_db()
    assert (link.permission, link.share_appointments) == ("edit", False)


def test_permission_alone_still_works(client_for, make_link, alex, mum):
    link = make_link(alex, mum, permission="view")
    assert patch(client_for(mum), link, {"permission": "edit"}).status_code == 200
    assert shares_of(link)["medications"] is True  # untouched


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"shares": {}},
        {"shares": {"medications": "maybe"}},
        {"shares": {"medications": None}},
        {"shares": "all"},
        {"permission": "owner"},
    ],
)
def test_bad_bodies_are_refused_and_change_nothing(client_for, make_link, alex, mum, body):
    link = make_link(alex, mum)
    assert patch(client_for(mum), link, body).status_code == 400
    assert shares_of(link)["medications"] is True


def test_unknown_switch_names_are_ignored(client_for, make_link, alex, mum):
    link = make_link(alex, mum)
    resp = patch(client_for(mum), link, {"shares": {"medications": False, "everything": True}})
    assert resp.status_code == 200
    assert not hasattr(link, "share_everything")


def test_the_caregiver_cannot_change_switches(client_for, make_link, alex, mum):
    link = make_link(alex, mum)
    resp = patch(client_for(alex), link, {"shares": {"lab_results": True}})
    assert resp.status_code == 403
    assert shares_of(link)["lab_results"] is False


def test_a_stranger_sees_a_404(client_for, make_link, alex, mum, stranger):
    link = make_link(alex, mum)
    assert patch(client_for(stranger), link, {"shares": {"lab_results": True}}).status_code == 404


@pytest.mark.parametrize("status", ["pending", "declined", "revoked"])
def test_only_active_links_can_change(client_for, make_link, alex, mum, status):
    link = make_link(alex, mum, status=status)
    resp = patch(client_for(mum), link, {"shares": {"medications": False}})
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "invalid_state"


# ---------- the effect ----------


def test_switching_off_closes_the_data_at_once(client_for, make_link, make_medication, alex, mum):
    link = make_link(alex, mum)
    make_medication(mum)
    assert client_for(alex).get("/api/medications/", {"profile": mum.id}).status_code == 200

    patch(client_for(mum), link, {"shares": {"medications": False}})

    assert client_for(alex).get("/api/medications/", {"profile": mum.id}).status_code == 403


def test_switching_on_a_new_category_opens_it(client_for, make_link, alex, mum):
    link = make_link(alex, mum)
    assert CareLink.objects.get().share_lab_results is False
    patch(client_for(mum), link, {"shares": {"lab_results": True}})
    assert shares_of(link)["lab_results"] is True
