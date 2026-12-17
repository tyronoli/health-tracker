from rest_framework import serializers

from apps.accounts.models import User

from .models import CareLink


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "display_name", "email"]
        read_only_fields = fields


class SharesSerializer(serializers.Serializer):
    """The four switches. Public names are the categories; the model fields are share_<name>."""

    medications = serializers.BooleanField(source="share_medications", required=False)
    appointments = serializers.BooleanField(source="share_appointments", required=False)
    lab_results = serializers.BooleanField(source="share_lab_results", required=False)
    measurements = serializers.BooleanField(source="share_measurements", required=False)


class CareLinkSerializer(serializers.ModelSerializer):
    caregiver = UserSummarySerializer(read_only=True)
    recipient = UserSummarySerializer(read_only=True)
    shares = SharesSerializer(source="*", read_only=True)

    class Meta:
        model = CareLink
        fields = [
            "id",
            "caregiver",
            "recipient",
            "permission",
            "status",
            "shares",
            "created_at",
            "responded_at",
        ]
        read_only_fields = fields


class InviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    permission = serializers.ChoiceField(
        choices=CareLink.Permission.choices, default=CareLink.Permission.VIEW
    )


class AcceptSerializer(serializers.Serializer):
    permission = serializers.ChoiceField(choices=CareLink.Permission.choices, required=False)


class LinkChangeSerializer(serializers.Serializer):
    """What the recipient may change on an active link: the access level and/or the switches."""

    permission = serializers.ChoiceField(choices=CareLink.Permission.choices, required=False)
    shares = SharesSerializer(required=False)

    def validate(self, attrs):
        if "permission" not in attrs and not attrs.get("shares"):
            raise serializers.ValidationError("Send a permission or at least one switch.")
        return attrs
