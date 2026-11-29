from rest_framework import serializers

from .models import PushSubscription


class KeysSerializer(serializers.Serializer):
    p256dh = serializers.CharField(max_length=200)
    auth = serializers.CharField(max_length=100)


class PushSubscriptionInputSerializer(serializers.Serializer):
    """The shape a browser's `subscription.toJSON()` produces. Extra fields are ignored."""

    endpoint = serializers.URLField(max_length=1000)
    keys = KeysSerializer()

    def validate_endpoint(self, value: str) -> str:
        if not value.startswith("https://"):
            raise serializers.ValidationError("Must be an https address.")
        return value


class PushSubscriptionSerializer(serializers.ModelSerializer):
    """What we show back. The keys are secrets and are never included."""

    class Meta:
        model = PushSubscription
        fields = ["id", "endpoint", "user_agent", "created_at"]
        read_only_fields = fields
