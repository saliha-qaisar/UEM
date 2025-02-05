# permissions_exception.py

from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import exception_handler
from rest_framework.exceptions import PermissionDenied


def custom_exception_handler(exc, context):
    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)

    # Now add the custom error response for PermissionDenied
    if isinstance(exc, PermissionDenied):
        response = Response({"error": str(exc)}, status=status.HTTP_403_FORBIDDEN)

    return response
