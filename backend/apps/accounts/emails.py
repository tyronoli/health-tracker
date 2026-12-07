import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import User

logger = logging.getLogger(__name__)


def send_password_reset(user: User) -> None:
    """Email a one-time link to set a new password.

    Never raises: the reset endpoint answers the same way whatever happens here. Failures
    are logged with the user id only. The link is never logged.

    The token is built from the user's id, password hash and the time. Setting a new
    password changes the hash, so a used link stops working with nothing stored.
    """
    try:
        if not user.email or not user.is_active:
            return
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = f"{settings.SITE_URL}/reset-password?uid={uid}&token={token}"
        minutes = settings.PASSWORD_RESET_TIMEOUT // 60
        body = (
            f"Hi {user.display_name or 'there'},\n\n"
            "Someone asked to reset the password of your Health Tracker account. "
            f"To choose a new password, open this link within {minutes // 60} hour:\n\n"
            f"{link}\n\n"
            "If you did not ask for this, ignore this message. Your password stays "
            "the same.\n\n"
            "This is a message from your Health Tracker. It is not medical advice.\n"
        )
        send_mail(
            "Reset your Health Tracker password",
            body,
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Could not send a password reset email to user %s", user.pk)
