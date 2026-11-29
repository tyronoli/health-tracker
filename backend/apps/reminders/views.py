from typing import cast

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.core.exceptions import Conflict

from . import push
from .models import PushSubscription
from .serializers import PushSubscriptionInputSerializer, PushSubscriptionSerializer


class PushNotConfigured(APIException):
    status_code = 503
    default_detail = "Push notifications are not set up on this server."
    default_code = "push_not_configured"


class VapidKeyView(APIView):
    """The public key the browser needs to subscribe. It is safe to share."""

    def get(self, request: Request) -> Response:
        if not settings.VAPID_PUBLIC_KEY:
            raise PushNotConfigured()
        return Response({"public_key": settings.VAPID_PUBLIC_KEY})


class SubscriptionListView(APIView):
    def get(self, request: Request) -> Response:
        user = cast(User, request.user)
        subscriptions = PushSubscription.objects.filter(user=user)
        return Response(PushSubscriptionSerializer(subscriptions, many=True).data)

    def post(self, request: Request) -> Response:
        user = cast(User, request.user)
        serializer = PushSubscriptionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        # One row per browser. If someone else logs in on this browser, it moves to them.
        subscription, created = PushSubscription.objects.update_or_create(
            endpoint=data["endpoint"],
            defaults={
                "user": user,
                "p256dh": data["keys"]["p256dh"],
                "auth": data["keys"]["auth"],
                "user_agent": request.headers.get("User-Agent", "")[:300],
            },
        )
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(PushSubscriptionSerializer(subscription).data, status=code)


class SubscriptionDetailView(APIView):
    def delete(self, request: Request, pk: int) -> Response:
        user = cast(User, request.user)
        # Scoping to the caller makes other people's ids look exactly like missing ones.
        deleted, _ = PushSubscription.objects.filter(pk=pk, user=user).delete()
        if not deleted:
            raise NotFound()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TestPushView(APIView):
    """Send a test notification to all of my devices."""

    __test__ = False  # not a pytest class

    def post(self, request: Request) -> Response:
        user = cast(User, request.user)
        if not push.is_configured():
            raise PushNotConfigured()
        sent = push.send_to_user(
            user, "Test notification", "Push notifications are working on this device.", url="/"
        )
        if sent == 0:
            raise Conflict(
                "No device could be reached. Turn push on again from this device.",
                code="no_subscription",
            )
        return Response({"sent": sent})
