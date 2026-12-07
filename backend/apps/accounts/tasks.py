from celery import shared_task

from .emails import send_password_reset
from .models import User


@shared_task
def send_password_reset_email(user_id: int) -> None:
    """Sent in the background so the reset endpoint answers at the same speed for every email."""
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is not None:
        send_password_reset(user)
