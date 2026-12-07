"""Every API endpoint, as (METHOD, path). Used by the authorization audit.

`{id}` stands for any object id. When you add an endpoint, add a row here AND a row in
test_authorization_audit.py. test_endpoint_inventory.py fails if you forget.
"""

ENDPOINTS = [
    ("GET", "/api/auth/csrf/"),
    ("POST", "/api/auth/register/"),
    ("POST", "/api/auth/login/"),
    ("POST", "/api/auth/logout/"),
    ("GET", "/api/auth/me/"),
    ("PATCH", "/api/auth/me/"),
    ("DELETE", "/api/auth/me/"),
    ("POST", "/api/auth/password/change/"),
    ("POST", "/api/auth/password/reset/"),
    ("POST", "/api/auth/password/reset/confirm/"),
    ("GET", "/api/notification-settings/"),
    ("PATCH", "/api/notification-settings/"),
    ("GET", "/api/profiles/"),
    ("GET", "/api/care-links/"),
    ("POST", "/api/care-links/"),
    ("PATCH", "/api/care-links/{id}/"),
    ("POST", "/api/care-links/{id}/accept/"),
    ("POST", "/api/care-links/{id}/decline/"),
    ("POST", "/api/care-links/{id}/revoke/"),
    ("GET", "/api/medications/"),
    ("POST", "/api/medications/"),
    ("GET", "/api/medications/{id}/"),
    ("PATCH", "/api/medications/{id}/"),
    ("DELETE", "/api/medications/{id}/"),
    ("POST", "/api/medications/{id}/refill/"),
    ("GET", "/api/medications/{id}/schedules/"),
    ("POST", "/api/medications/{id}/schedules/"),
    ("PATCH", "/api/schedules/{id}/"),
    ("DELETE", "/api/schedules/{id}/"),
    ("GET", "/api/doses/"),
    ("POST", "/api/doses/"),
    ("GET", "/api/doses/today/"),
    ("PATCH", "/api/doses/{id}/"),
    ("GET", "/api/refills/low-supply/"),
    ("GET", "/api/appointments/"),
    ("POST", "/api/appointments/"),
    ("GET", "/api/appointments/{id}/"),
    ("PATCH", "/api/appointments/{id}/"),
    ("DELETE", "/api/appointments/{id}/"),
    ("GET", "/api/push/vapid-public-key/"),
    ("GET", "/api/push/subscriptions/"),
    ("POST", "/api/push/subscriptions/"),
    ("DELETE", "/api/push/subscriptions/{id}/"),
    ("POST", "/api/push/test/"),
    ("GET", "/api/export/"),
]

# Endpoints that work without logging in.
PUBLIC = {
    ("GET", "/api/auth/csrf/"),
    ("POST", "/api/auth/register/"),
    ("POST", "/api/auth/login/"),
    ("POST", "/api/auth/password/reset/"),
    ("POST", "/api/auth/password/reset/confirm/"),
}
