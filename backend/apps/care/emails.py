import logging

from django.conf import settings
from django.core.mail import send_mail

from apps.accounts.models import NotificationSettings

from .models import CareLink

logger = logging.getLogger(__name__)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def send_invitation(link: CareLink) -> None:
    """Tell the recipient that someone asked to see their profile.

    Never raises. The invite API answers the same way whether or not an account exists,
    so a mail problem must not change that response. Failures are logged with the user
    id only.
    """
    recipient = link.recipient
    try:
        if not recipient.email or not NotificationSettings.for_user(recipient).email_enabled:
            return

        caregiver = link.caregiver
        name = _one_line(caregiver.display_name or caregiver.email)
        access = "can edit" if link.permission == CareLink.Permission.EDIT else "view only"
        body = (
            f"Hi {recipient.display_name or 'there'},\n\n"
            f"{name} asked to see your medications, doses and appointments in Health Tracker.\n"
            f"Access requested: {access}.\n\n"
            "Nothing is shared until you accept. You can accept, decline or limit the access "
            f"here: {settings.SITE_URL}/care\n\n"
            "This is a message from your Health Tracker. It is not medical advice.\n"
        )
        send_mail(
            f"{name} asked to see your Health Tracker profile",
            body,
            settings.DEFAULT_FROM_EMAIL,
            [recipient.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Could not send a care invitation email to user %s", recipient.pk)
