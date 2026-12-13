"""Rate limits for the endpoints attackers like: login, register, invites.

A throttle counts requests per "key" in Django's cache and answers 429 over the limit.
The rates live in settings.py (REST_FRAMEWORK > DEFAULT_THROTTLE_RATES).
"""

import hashlib

from rest_framework.exceptions import ParseError
from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle
from rest_framework.views import APIView


class IpThrottle(SimpleRateThrottle):
    """One counter per client IP. get_ident() honours NUM_PROXIES (see settings)."""

    def get_cache_key(self, request: Request, view: APIView) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class EmailThrottle(SimpleRateThrottle):
    """One counter per email in the request body (hashed, so the address is not stored)."""

    def get_cache_key(self, request: Request, view: APIView) -> str | None:
        try:
            data = request.data
        except ParseError:
            return None  # let the view report the broken body as a normal 400
        email = data.get("email") if hasattr(data, "get") else None
        if not isinstance(email, str) or not email.strip():
            return None  # nothing to count; the IP limit still applies
        digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}


class LoginIpThrottle(IpThrottle):
    scope = "login_ip"


class LoginEmailThrottle(EmailThrottle):
    scope = "login_email"


class RegisterIpThrottle(IpThrottle):
    scope = "register_ip"


class InviteThrottle(UserRateThrottle):
    """One counter per logged-in user."""

    scope = "invite"


class PasswordChangeThrottle(UserRateThrottle):
    """One counter per logged-in user, so a hijacked session can't guess the old password."""

    scope = "password_change"


class PasswordResetIpThrottle(IpThrottle):
    scope = "password_reset_ip"


class PasswordResetEmailThrottle(EmailThrottle):
    """Stops someone mail-bombing a victim. Counts unknown emails too, so it leaks nothing."""

    scope = "password_reset_email"


class PasswordResetConfirmIpThrottle(IpThrottle):
    scope = "password_reset_confirm_ip"


class ExportThrottle(UserRateThrottle):
    """The export reads every row the user owns, so keep it occasional."""

    scope = "export"


class AccountDeleteThrottle(UserRateThrottle):
    """Wrong passwords count too, so a hijacked session can't guess its way to a deletion."""

    scope = "account_delete"


class UploadThrottle(UserRateThrottle):
    """One counter per logged-in user, so nobody can fill the disk quickly."""

    scope = "upload"
