import logging
from typing import cast

from django.contrib.auth import login, logout, update_session_auth_hash
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import ValidationError as ApiValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from apps.core.throttling import (
    AccountDeleteThrottle,
    ExportThrottle,
    LoginEmailThrottle,
    LoginIpThrottle,
    PasswordChangeThrottle,
    PasswordResetConfirmIpThrottle,
    PasswordResetEmailThrottle,
    PasswordResetIpThrottle,
    RegisterIpThrottle,
)

from .export import build_export
from .export_xlsx import XLSX_CONTENT_TYPE, build_workbook
from .models import NotificationSettings, User
from .serializers import (
    AccountDeleteSerializer,
    LoginSerializer,
    NotificationSettingsSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
)
from .tasks import send_password_reset_email

logger = logging.getLogger(__name__)

BACKEND = "django.contrib.auth.backends.ModelBackend"


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [RegisterIpThrottle]

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user, backend=BACKEND)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [LoginIpThrottle, LoginEmailThrottle]

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user, backend=BACKEND)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_throttles(self) -> list[BaseThrottle]:
        # Only deleting is limited. Reading and editing your own details is not.
        if self.request.method == "DELETE":
            return [AccountDeleteThrottle()]
        return []

    def get_object(self) -> User:
        return self.request.user  # type: ignore[return-value]

    def delete(self, request: Request) -> Response:
        serializer = AccountDeleteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = cast(User, request.user)
        with transaction.atomic():
            user.delete()  # the database cascades to everything the user owns
        logout(request)  # ends this session; other sessions die because the user is gone
        return Response(status=status.HTTP_204_NO_CONTENT)


class NotificationSettingsView(RetrieveUpdateAPIView):
    serializer_class = NotificationSettingsSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self) -> NotificationSettings:
        prefs, _ = NotificationSettings.objects.get_or_create(user=cast(User, self.request.user))
        return prefs


class PasswordChangeView(APIView):
    throttle_classes = [PasswordChangeThrottle]

    def post(self, request: Request) -> Response:
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = cast(User, request.user)
        user.set_password(serializer.validated_data["new_password"])  # hashes it
        user.save(update_fields=["password"])
        # Changing the password invalidates every session. This keeps the current one alive;
        # all other devices have to log in again.
        update_session_auth_hash(request, user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [PasswordResetIpThrottle, PasswordResetEmailThrottle]

    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is not None:
            try:
                send_password_reset_email.delay(user.pk)
            except Exception:
                # A broken queue must not change the answer (it would reveal the account).
                logger.exception("Could not queue a password reset email for user %s", user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)  # the same for every email


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [PasswordResetConfirmIpThrottle]

    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])  # the new hash also ends every session and old link
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExportView(APIView):
    throttle_classes = [ExportThrottle]

    def get(self, request: Request) -> Response | HttpResponse:
        user = cast(User, request.user)
        kind = request.query_params.get("as", "json")
        if kind not in ("json", "xlsx"):
            raise ApiValidationError({"as": ["Must be 'json' or 'xlsx'."]})
        now = timezone.now()
        data = build_export(user, now)
        filename = f"health-tracker-export-{now:%Y-%m-%d}.{kind}"
        disposition = f'attachment; filename="{filename}"'
        if kind == "xlsx":
            return HttpResponse(
                build_workbook(data),
                content_type=XLSX_CONTENT_TYPE,
                headers={"Content-Disposition": disposition},
            )
        return Response(data, headers={"Content-Disposition": disposition})
