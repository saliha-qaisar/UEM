from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import exception_handler
from rest_framework.exceptions import (
    PermissionDenied,
    AuthenticationFailed,
    NotAuthenticated,
)


def custom_exception_handler(exc, context):
    """
    MAP DRF default error response to meem-facility-api custom response
    """

    response = exception_handler(exc, context)
    if isinstance(exc, AuthenticationFailed):
        response = Response({"error": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
    elif isinstance(exc, NotAuthenticated):
        response = Response({"error": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
    elif isinstance(exc, PermissionDenied):
        response = Response({"error": str(exc)}, status=status.HTTP_403_FORBIDDEN)

    return response
