import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

load_dotenv()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")

def encode_token(payload):
    token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=ALGORITHM
    )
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
    now = datetime.now(tz=timezone.utc)
    payload = {
        "id": user.id,
        "exp": now + timedelta(hours=int(TOKEN_TIMEOUT))
    }
    
    if hasattr(user, "phone_number"):
        payload["phone_number"] = str(user.phone_number)
    elif hasattr(user, "email"):
        payload["email"] = user.email

    access_token = encode_token(payload)

    user.authenticated_at = now
    user.last_activity = now
    user.is_logged_in = True
    user.token = access_token
    user.save(update_fields=["authenticated_at", "last_activity", "is_logged_in", "token"])

    return access_token
