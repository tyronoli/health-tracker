import pytest
from django.contrib.auth.models import AnonymousUser
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.care.models import Category
from apps.care.permissions import can_access_profile, get_target_profile

pytestmark = pytest.mark.django_db

MEDS = Category.MEDICATIONS


# --- can_access_profile ---


def test_owner_can_read_and_write(alex):
    assert can_access_profile(alex, alex)
    assert can_access_profile(alex, alex, write=True)
    for category in Category:  # the owner is never limited by switches
        assert can_access_profile(alex, alex, write=True, category=category)


def test_stranger_is_denied(alex, stranger):
    assert not can_access_profile(stranger, alex)
    assert not can_access_profile(stranger, alex, write=True)


def test_anonymous_is_denied(alex):
    assert not can_access_profile(AnonymousUser(), alex)


@pytest.mark.parametrize("status", ["pending", "declined", "revoked"])
def test_non_active_links_grant_nothing(make_link, alex, mum, status):
    make_link(alex, mum, status=status, permission="edit")
    assert not can_access_profile(alex, mum)
    assert not can_access_profile(alex, mum, write=True)
    assert not can_access_profile(alex, mum, category=MEDS)


def test_active_view_link_allows_read_only(make_link, alex, mum):
    make_link(alex, mum, status="active", permission="view")
    assert can_access_profile(alex, mum, category=MEDS)
    assert not can_access_profile(alex, mum, write=True, category=MEDS)


def test_active_edit_link_allows_read_and_write(make_link, alex, mum):
    make_link(alex, mum, status="active", permission="edit")
    assert can_access_profile(alex, mum, category=MEDS)
    assert can_access_profile(alex, mum, write=True, category=MEDS)


def test_link_is_one_directional(make_link, alex, mum):
    make_link(alex, mum, status="active", permission="edit")
    assert not can_access_profile(mum, alex, category=MEDS)
    assert not can_access_profile(mum, alex, write=True, category=MEDS)


def test_link_does_not_extend_to_third_parties(make_link, alex, mum, stranger):
    make_link(alex, mum, status="active", permission="edit")
    assert not can_access_profile(stranger, mum, category=MEDS)
    assert not can_access_profile(alex, stranger, category=MEDS)


# --- get_target_profile (reads the ?profile= value) ---


def test_no_profile_means_self(alex):
    assert get_target_profile(alex, None, category=MEDS) == alex
    assert get_target_profile(alex, "", category=MEDS) == alex


def test_own_id_is_allowed(alex):
    assert get_target_profile(alex, str(alex.id), category=MEDS) == alex


def test_linked_profile_is_allowed(make_link, alex, mum):
    make_link(alex, mum)
    assert get_target_profile(alex, str(mum.id), category=MEDS) == mum


def test_unknown_id_is_denied_like_any_other(alex):
    with pytest.raises(PermissionDenied):
        get_target_profile(alex, 999999, category=MEDS)


def test_unlinked_profile_is_denied(alex, stranger):
    with pytest.raises(PermissionDenied):
        get_target_profile(alex, stranger.id, category=MEDS)


def test_write_needs_an_edit_link(make_link, alex, mum):
    make_link(alex, mum, permission="view")
    with pytest.raises(PermissionDenied):
        get_target_profile(alex, mum.id, write=True, category=MEDS)


def test_malformed_id_is_a_validation_error(alex):
    with pytest.raises(ValidationError):
        get_target_profile(alex, "abc", category=MEDS)
