import os
from datetime import datetime, timedelta, timezone
from rest_framework.response import Response
from dotenv import load_dotenv
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from users.utils import get_user_from_token
from rest_framework import status

load_dotenv()

TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")
SESSION_TIMEOUT = os.getenv("SESSION_TIMEOUT")


class UserLoggedInAuthentication(BaseAuthentication):
    def authenticate(self, request):
        try:
            user = get_user_from_token(request)
        except Exception as e:

            raise AuthenticationFailed(
                "Your authentication token has expired. Please log in again."
            )
        if user is None:
            return None

        if not user:
            raise AuthenticationFailed("User not found")

        if user.is_blocked:
            raise AuthenticationFailed("Your account is blocked. Please contact Admin.")

        now = datetime.now(tz=timezone.utc)

        if user.last_activity and (
            (now - user.last_activity) > timedelta(hours=int(SESSION_TIMEOUT))
        ):
            raise AuthenticationFailed("Session expired due to inactivity.")

        if not user.is_active:
            raise AuthenticationFailed("Account is inactive.")

        if not user.is_logged_in:
            raise AuthenticationFailed("User is logged out.")

        user.last_activity = now
        user.save(update_fields=["last_activity"])

        return (user, None)
