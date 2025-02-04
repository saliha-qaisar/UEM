import os
from datetime import datetime, timedelta, timezone

from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.authentications import UserLoggedInAuthentication

load_dotenv()

TOKEN_TIMEOUT = int(os.getenv("TOKEN_TIMEOUT"))


class LogoutViewSet(viewsets.ViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["POST"])
    def logout(self, request):
        user = request.user

        now = datetime.now(tz=timezone.utc)
        user.authenticated_at = now - timedelta(hours=TOKEN_TIMEOUT)

        user.is_logged_in = False

        user.save(update_fields=["authenticated_at", "is_logged_in"])

        if hasattr(user, "phone_number"):
            cache.delete(f'otp_{user.phone_number}')
            cache.delete(f'resend_otp_{user.phone_number}')

        return Response(
            {"details": "Successfully logged out"}, status=status.HTTP_200_OK
        )
