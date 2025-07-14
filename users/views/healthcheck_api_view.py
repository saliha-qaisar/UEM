from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from users.enums import UserResponse


class HealthCheckAPIView(APIView):
    """
    HealthCheckAPIView is a Django REST Framework view that provides an endpoint
    for checking the health status of the API.

    This view responds to GET requests and returns a simple JSON response
    indicating the status of the API.

    Attributes:
        None
    """

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        """
        Handle GET requests for the health check

        This method returns a JSON response with the current status of the API.

        Args:
            request: The HTTP request object containing metadata about the request.
        """
        return Response(
            {"details": UserResponse.USER_200_OK}, status=status.HTTP_200_OK
        )
