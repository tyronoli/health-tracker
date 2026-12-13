from rest_framework import serializers

from .models import Upload


class UploadSerializer(serializers.ModelSerializer):
    """What the API returns. `stored_name` is deliberately left out."""

    class Meta:
        model = Upload
        fields = ["id", "owner", "kind", "original_name", "content_type", "size", "created_at"]
        read_only_fields = fields


class UploadInputSerializer(serializers.Serializer):
    file = serializers.FileField()
    kind = serializers.CharField()
