"""Remove the file from disk when its Upload row is deleted.

A database cascade (for example from deleting an account) never touches the disk, so this
signal does it. Django calls it for every deleted Upload, including cascaded ones.
"""

import logging
from typing import Any

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from . import storage
from .models import Upload

logger = logging.getLogger(__name__)


def _remove_file(upload_id: int | None, stored_name: str) -> None:
    try:
        storage.delete(stored_name)
    except OSError:
        # The row is already gone. Log ids only, never names (CONTEXT.md reminders rule).
        logger.exception("Could not delete the file of upload %s", upload_id)


@receiver(post_delete, sender=Upload)
def delete_file_after_commit(sender: type[Upload], instance: Upload, **kwargs: Any) -> None:
    # Wait for the commit: if the transaction rolls back, the row stays, so the file must too.
    name = instance.stored_name
    upload_id = instance.pk
    transaction.on_commit(lambda: _remove_file(upload_id, name))
