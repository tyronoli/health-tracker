from django.contrib.auth.models import AnonymousUser
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import User

from .models import CareLink, Category


def can_access_profile(
    request_user: User | AnonymousUser,
    target_user: User,
    *,
    write: bool = False,
    category: Category | None = None,
) -> bool:
    """The one place that decides whose data a user may touch.

    `category` is the kind of data. A caregiver needs the link's switch for it to be on.
    Leave it out ONLY to ask "is there an active link at all" (the profile list). Anything
    that returns or changes data must pass a category (the two helpers below require it).
    """
    if not request_user.is_authenticated:
        return False
    if request_user.pk == target_user.pk:
        return True  # the owner is never limited by switches
    links = CareLink.objects.filter(
        caregiver=request_user,
        recipient=target_user,
        status=CareLink.Status.ACTIVE,
    )
    if write:
        links = links.filter(permission=CareLink.Permission.EDIT)
    if category is not None:
        links = links.filter(**{f"share_{category.value}": True})
    return links.exists()


def get_target_profile(
    user: User, profile_id: str | int | None, *, category: Category, write: bool = False
) -> User:
    """Turn a ?profile=<id> value into a user the caller may access, or raise."""
    if profile_id in (None, ""):
        return user
    try:
        target_id = int(profile_id)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise ValidationError({"profile": ["Must be a valid user id."]}) from None

    target = User.objects.filter(pk=target_id, is_active=True).first()
    if target is None or not can_access_profile(user, target, write=write, category=category):
        # Same answer for "doesn't exist", "not yours" and "switched off": nothing leaks.
        raise PermissionDenied("You do not have access to this profile.")
    return target


def check_object_access(
    user: User, owner: User, *, category: Category, write: bool = False
) -> None:
    """Object-level gate: not visible at all -> 404; visible but read-only -> 403."""
    if not can_access_profile(user, owner, category=category):
        raise NotFound()
    if write and not can_access_profile(user, owner, write=True, category=category):
        raise PermissionDenied("You only have view access to this profile.")
