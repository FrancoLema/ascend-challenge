import secrets

from django.conf import settings
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed


class ServiceTokenAuthentication(BaseAuthentication):
    """Validate a shared service secret configured separately in each deployment.

    DRF's TokenAuthentication stores tokens associated with Django users;
    this internal API authenticates a service using a configured shared secret.
    """

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        expected = settings.INTERNAL_SERVICE_TOKEN.encode()
        if (
            len(parts) != 2
            or parts[0].lower() != b"bearer"
            or not expected
            or not secrets.compare_digest(parts[1], expected)
        ):
            raise AuthenticationFailed("Invalid or missing service token.")
        return (None, None)

    def authenticate_header(self, request):
        return "Bearer"
