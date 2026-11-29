import json
import logging

from django.conf import settings
from pywebpush import WebPushException, webpush

from apps.accounts.models import User

from .models import PushSubscription

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def _send_one(subscription: PushSubscription, message: str, ttl: int) -> bool:
    """Send to one device. A gone subscription is deleted. Logs ids only, never content."""
    try:
        webpush(
            subscription_info={
                "endpoint": subscription.endpoint,
                "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
            },
            data=message,
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            vapid_claims={"sub": settings.VAPID_SUBJECT},  # a fresh dict: pywebpush edits it
            ttl=ttl,
        )
    except WebPushException as exc:
        status = getattr(exc.response, "status_code", None)
        if status in (404, 410):  # the browser unsubscribed or the subscription expired
            subscription.delete()
            logger.info("Removed a dead push subscription of user %s", subscription.user_id)
        else:
            logger.warning(
                "Push to subscription %s of user %s failed (status %s)",
                subscription.pk,
                subscription.user_id,
                status,
            )
        return False
    except Exception:
        logger.exception("Push to a subscription of user %s failed", subscription.user_id)
        return False
    return True


def send_to_user(user: User, title: str, body: str, *, url: str = "/", ttl: int = 3600) -> int:
    """Push one notification to every device of the user. Returns how many devices got it.

    `ttl` is how many seconds the push service may hold the message for an offline device.
    This does not look at the user's push on/off switch: callers decide that.
    """
    if not is_configured():
        return 0
    message = json.dumps({"title": title, "body": body, "url": url})
    delivered = 0
    for subscription in list(PushSubscription.objects.filter(user=user)):
        if _send_one(subscription, message, ttl):
            delivered += 1
    return delivered
