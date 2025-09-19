import os
from datetime import datetime, timedelta
from django.utils import timezone
import jwt
from dotenv import load_dotenv

from users.models.user_token import UserToken

load_dotenv()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")


def encode_token(payload):
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=ALGORITHM)
    return token


def decode_token(token):
    payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=ALGORITHM)
    return payload


def authenticate_and_generate_token(user):
    """
    Handles authentication logic for Employee, Coordinator, and Client.

    Args:
        user (Model instance): The user object (Employee, Coordinator, or Client).

    Returns:
        str: The generated access token.
    """
    tz = timezone.get_current_timezone()
    now = datetime.now(tz=tz)
    payload = {"id": user.id, "exp": now + timedelta(hours=int(TOKEN_TIMEOUT))}

    if hasattr(user, "phone_number"):
        payload["phone_number"] = str(user.phone_number)
    elif hasattr(user, "email"):
        payload["email"] = user.email

    access_token = encode_token(payload)

    UserToken.objects.create(
        user=user,
        token=access_token,
        created_at=now,
    )

    user.last_activity = now
    user.is_logged_in = True
    user.save(update_fields=["last_activity", "is_logged_in"])

    return access_token
