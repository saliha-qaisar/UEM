from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from users.permissions import IsLoggedIn
from users.enums import UserStatusCodes
from rest_framework.response import Response
from rest_framework import status


class LogoutAPIView(APIView):
    """
    API view for logging out a user.

    This view is used to log out a user by setting their `is_logged_in` field to `False`.
    """

    permission_classes = [IsLoggedIn, IsAuthenticated]

    def post(self, request):
        """
        Handle POST requests for the logout API.

        Args:
            request: The incoming request object.

        Returns:
            A response object indicating success or failure of the logout.
        """

        user = request.user
        user.is_logged_in = False
        user.save()

        return Response(
            {"detail": "Successfully logged out."},
            status=status.HTTP_205_RESET_CONTENT,
        )
