"""Creating an upload: validate, check the quota, write the file, record it.

Views must stay thin (CONTEXT.md rule 1), so everything lives here.
"""

import uuid
from pathlib import PurePath

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.db.models import Sum
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.care.models import Category

from . import storage, validation
from .models import Upload

MAX_NAME_LENGTH = 200


def clean_name(raw: str) -> str:
    """A display name: no folders, no control characters, not too long."""
    name = raw.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[:MAX_NAME_LENGTH] or "upload"


def create_upload(owner: User, kind: str, uploaded: UploadedFile) -> Upload:
    if kind not in Upload.Kind.values:
        raise ValidationError({"kind": ["Not a valid kind."]})

    limit = settings.UPLOAD_MAX_BYTES
    data = uploaded.read(limit + 1)  # never read more than one byte past the limit
    if len(data) == 0:
        raise ValidationError({"file": ["The file is empty."]})
    if len(data) > limit:
        raise ValidationError({"file": [f"The file is larger than {limit // (1024 * 1024)} MB."]})

    content_type = validation.detect_content_type(data)
    if content_type is None:
        raise ValidationError({"file": ["Only JPEG, PNG, WebP images and PDF files are allowed."]})

    stored_name = f"{uuid.uuid4().hex}{validation.EXTENSIONS[content_type]}"

    with transaction.atomic():
        # Lock this person's row so two uploads at the same moment can't both pass the
        # quota check (CONTEXT.md rule 13).
        User.objects.select_for_update().get(pk=owner.pk)
        used = Upload.objects.filter(owner=owner).aggregate(total=Sum("size"))["total"] or 0
        if used + len(data) > settings.UPLOAD_QUOTA_BYTES:
            raise ValidationError({"file": ["You have reached your storage limit."]})

        # Row first, file second: if the write fails, the row rolls back with it.
        upload = Upload.objects.create(
            owner=owner,
            kind=kind,
            original_name=clean_name(uploaded.name or ""),
            content_type=content_type,
            size=len(data),
            stored_name=stored_name,
        )
        storage.save(stored_name, data)
    return upload


def display_name(upload: Upload) -> str:
    """The name shown on download: what the user called it, but with the real extension."""
    return PurePath(upload.original_name).stem + validation.EXTENSIONS[upload.content_type]


def delete_upload(upload: Upload) -> None:
    """Delete the row. The file goes with it (see signals.py)."""
    upload.delete()


# Which sharing switch decides who may see each kind of file.
KIND_CATEGORY: dict[str, Category] = {
    Upload.Kind.MEDICINE_IMAGE.value: Category.MEDICATIONS,
    Upload.Kind.LAB_RESULT.value: Category.LAB_RESULTS,
}


def category_for_kind(kind: object) -> Category | None:
    return KIND_CATEGORY.get(kind) if isinstance(kind, str) else None


def category_of(upload: Upload) -> Category:
    return KIND_CATEGORY[upload.kind]
