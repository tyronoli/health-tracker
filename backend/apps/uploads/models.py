from django.conf import settings
from django.db import models


class Upload(models.Model):
    """One uploaded file. The bytes live in the private folder under `stored_name`.

    Database cascades do NOT delete files on disk, so whoever deletes an Upload (or its
    owner) must also delete the file. That is wired up in V1.1-1c.
    """

    class Kind(models.TextChoices):
        MEDICINE_IMAGE = "medicine_image", "Medicine image"
        LAB_RESULT = "lab_result", "Lab result"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="uploads"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    original_name = models.CharField(max_length=200)  # for display only, never used as a path
    content_type = models.CharField(max_length=50)  # detected from the bytes
    size = models.PositiveIntegerField()  # bytes
    stored_name = models.CharField(max_length=64, unique=True)  # random, e.g. 3f2a....jpg
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "kind"])]

    def __str__(self) -> str:
        return f"Upload {self.pk} ({self.kind}) of user {self.owner_id}"
