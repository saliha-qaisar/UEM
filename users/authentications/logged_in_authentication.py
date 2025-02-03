import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from users.models import BaseUser
from users.utils import decode_token

load_dotenv()

TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")
SESSION_TIMEOUT = os.getenv("SESSION_TIMEOUT")


class UserLoggedInAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return None

        token = auth_header.split(" ")[1]

        try:
            payload = decode_token(token)
            user_id = payload.get("id")
            user = BaseUser.objects.get(id=user_id)

            if token != user.token:
                raise AuthenticationFailed("Invalid token")

        except Exception:
            raise AuthenticationFailed("Invalid token")

        if not user:
            raise AuthenticationFailed("User not found")

        if user.is_blocked:
            raise AuthenticationFailed("Account is blocked.")

        now = datetime.now(tz=timezone.utc)

        if user.authenticated_at and (
            (now - user.authenticated_at) > timedelta(hours=int(TOKEN_TIMEOUT))
        ):
            raise AuthenticationFailed("Authentication expired. Please log in again.")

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
