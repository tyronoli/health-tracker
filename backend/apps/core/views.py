from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.defaults import server_error as django_server_error


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    return JsonResponse(
        {"error": {"code": "permission_denied", "message": "CSRF check failed."}}, status=403
    )


@csrf_exempt  # an unknown URL is always a 404, never a CSRF error
def api_not_found(request: HttpRequest, *args: object, **kwargs: object) -> JsonResponse:
    """Catch-all for /api/ URLs that match no route. Must stay LAST in config/urls.py."""
    return JsonResponse({"error": {"code": "not_found", "message": "Not found."}}, status=404)


def server_error(request: HttpRequest) -> HttpResponse:
    """Django calls this (as handler500) when a view crashes and DEBUG is off.

    The message is fixed on purpose: never put exception text in it. Django has already
    logged the full traceback by the time this runs.
    """
    if request.path.startswith("/api/"):
        return JsonResponse(
            {
                "error": {
                    "code": "server_error",
                    "message": "Something went wrong on our side. Please try again.",
                }
            },
            status=500,
        )
    return django_server_error(request)
