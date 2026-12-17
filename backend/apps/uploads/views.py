import logging
from typing import cast

from django.http import FileResponse
from django.http.response import HttpResponseBase
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.care.permissions import check_object_access, get_target_profile
from apps.core.negotiation import IgnoreClientContentNegotiation
from apps.core.throttling import UploadThrottle

from . import services, storage
from .models import Upload
from .serializers import UploadInputSerializer, UploadSerializer

logger = logging.getLogger(__name__)


def readable_upload(user: User, pk: int) -> Upload:
    """The one place that decides who may read an upload.

    Missing and forbidden look the same (404). V1.1-2 adds the care link's category
    switch here, so no view needs its own check (CONTEXT.md rule 19).
    """
    upload = Upload.objects.select_related("owner").filter(pk=pk).first()
    if upload is None:
        raise NotFound()
    check_object_access(user, upload.owner, category=services.category_of(upload))
    return upload


class UploadCreateView(APIView):
    parser_classes = [MultiPartParser]  # files only; the project default is JSON only
    throttle_classes = [UploadThrottle]

    @extend_schema(
        request={"multipart/form-data": UploadInputSerializer}, responses=UploadSerializer
    )
    def post(self, request: Request) -> Response:
        user = cast(User, request.user)
        # Access first, then the body (CONTEXT.md rule 3). The owner comes from the profile.
        profile_id = request.data.get("profile") if isinstance(request.data, dict) else None
        kind = request.data.get("kind") if isinstance(request.data, dict) else None
        category = services.category_for_kind(kind)

        if category is None:
            raise ValidationError({"kind": ["Not a valid kind."]})

        owner = get_target_profile(user, profile_id, write=True, category=category)
        serializer = UploadInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = services.create_upload(
            owner, serializer.validated_data["kind"], serializer.validated_data["file"]
        )
        return Response(UploadSerializer(upload).data, status=status.HTTP_201_CREATED)


class UploadDetailView(APIView):
    @extend_schema(responses=UploadSerializer)
    def get(self, request: Request, pk: int) -> Response:
        upload = readable_upload(cast(User, request.user), pk)
        return Response(UploadSerializer(upload).data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, pk: int) -> Response:
        user = cast(User, request.user)
        upload = readable_upload(user, pk)  # 404 if the caller cannot see it at all
        check_object_access(user, upload.owner, write=True, category=services.category_of(upload))
        services.delete_upload(upload)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ServeUploadView(APIView):
    """Streams the bytes. Base class for viewing and downloading."""

    content_negotiation_class = IgnoreClientContentNegotiation
    as_attachment = False
    owner_only = False

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request: Request, pk: int) -> HttpResponseBase:
        user = cast(User, request.user)
        upload = readable_upload(user, pk)
        if self.owner_only and upload.owner_id != user.pk:
            raise PermissionDenied("Only the owner can download this file.")
        try:
            handle = storage.open_file(upload.stored_name)
        except FileNotFoundError:
            logger.error("Upload %s has no file on disk", upload.pk)  # ids only, no names
            raise NotFound() from None
        return FileResponse(
            handle,
            content_type=upload.content_type,  # what we detected, never what the user said
            as_attachment=self.as_attachment,
            filename=services.display_name(upload),
            headers={
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, no-store",
            },
        )


class UploadFileView(ServeUploadView):
    """Show the file in the app. Allowed for anyone who can see the owner's profile."""


class UploadDownloadView(ServeUploadView):
    """Save the file to the device. The owner only (a viewer can still see it, but this
    does not stop screenshots)."""

    as_attachment = True
    owner_only = True
