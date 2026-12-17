import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.care import services
from apps.care.models import CareLink
from apps.core.exceptions import Conflict

pytestmark = pytest.mark.django_db


def stale_copy(link):
    """A copy loaded now. Later changes to the database will not show up in it."""
    return CareLink.objects.get(pk=link.pk)


def change_behind_its_back(link, **fields):
    CareLink.objects.filter(pk=link.pk).update(**fields)


# ---------- a stale copy must not win ----------


def test_accepting_a_link_that_was_just_revoked_conflicts(make_link, alex, mum):
    link = make_link(alex, mum, status="pending", permission="edit")
    stale = stale_copy(link)
    change_behind_its_back(link, status="revoked")

    with pytest.raises(Conflict) as caught:
        services.accept_invite(stale, mum)

    assert caught.value.get_codes() == "invalid_state"
    link.refresh_from_db()
    assert link.status == "revoked"  # the accept did not overwrite it


def test_declining_a_link_that_was_just_accepted_conflicts(make_link, alex, mum):
    link = make_link(alex, mum, status="pending")
    stale = stale_copy(link)
    change_behind_its_back(link, status="active")

    with pytest.raises(Conflict):
        services.decline_invite(stale, mum)

    link.refresh_from_db()
    assert link.status == "active"  # a late decline must not end an active link


def test_revoking_a_link_that_was_just_declined_conflicts(make_link, alex, mum):
    link = make_link(alex, mum, status="pending")
    stale = stale_copy(link)
    change_behind_its_back(link, status="declined")

    with pytest.raises(Conflict):
        services.revoke(stale, alex)

    link.refresh_from_db()
    assert link.status == "declined"


def test_changing_the_permission_of_a_link_that_was_just_revoked_conflicts(make_link, alex, mum):
    link = make_link(alex, mum, status="active", permission="view")
    stale = stale_copy(link)
    change_behind_its_back(link, status="revoked")

    with pytest.raises(Conflict):
        services.change_permission(stale, mum, "edit")

    link.refresh_from_db()
    assert (link.status, link.permission) == ("revoked", "view")


def test_the_returned_link_reflects_the_saved_state(make_link, alex, mum):
    link = make_link(alex, mum, status="pending", permission="edit")
    result = services.accept_invite(stale_copy(link), mum, "view")
    assert (result.status, result.permission) == ("active", "view")
    link.refresh_from_db()
    assert (link.status, link.permission) == ("active", "view")


# ---------- the row really is locked ----------


def run_accept(link, alex, mum):
    services.accept_invite(link, mum)


def run_decline(link, alex, mum):
    services.decline_invite(link, mum)


def run_revoke(link, alex, mum):
    services.revoke(link, alex)


def run_change_permission(link, alex, mum):
    services.change_permission(link, mum, "edit")


@pytest.mark.parametrize(
    "action,status",
    [
        (run_accept, "pending"),
        (run_decline, "pending"),
        (run_revoke, "pending"),
        (run_change_permission, "active"),
    ],
)
def test_every_state_change_locks_the_row(make_link, alex, mum, action, status):
    link = make_link(alex, mum, status=status)

    with CaptureQueriesContext(connection) as queries:
        action(link, alex, mum)

    assert any("FOR UPDATE" in q["sql"] for q in queries.captured_queries)


def test_changing_switches_locks_the_row(make_link, alex, mum):
    link = make_link(alex, mum, status="active")

    with CaptureQueriesContext(connection) as queries:
        services.change_link(link, mum, shares={"share_lab_results": True})

    assert any("FOR UPDATE" in q["sql"] for q in queries.captured_queries)


def test_changing_switches_on_a_link_that_was_just_revoked_conflicts(make_link, alex, mum):
    link = make_link(alex, mum, status="active")
    stale = stale_copy(link)
    change_behind_its_back(link, status="revoked")

    with pytest.raises(Conflict):
        services.change_link(stale, mum, shares={"share_lab_results": True})

    link.refresh_from_db()
    assert link.share_lab_results is False
