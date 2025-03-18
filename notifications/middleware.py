import jwt
from urllib.parse import parse_qs
from django.contrib.auth.models import AnonymousUser
from django.conf import settings
from django.contrib.auth import get_user_model
from channels.middleware import BaseMiddleware
from asgiref.sync import sync_to_async
from users.utils import decode_token

User = get_user_model()

class WebSocketJWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        """Middleware to authenticate WebSocket connections using JWT tokens from query params."""
        query_string = parse_qs(scope["query_string"].decode())
        token = query_string.get("token", [None])[0]

        if token:
            scope["user"] = await self.get_user_from_token(token)
        else:
            scope["user"] = AnonymousUser()
        
        if isinstance(scope["user"], AnonymousUser):
            await send({
                "type": "websocket.close",
                "code": 403
            })
            return

        return await super().__call__(scope, receive, send)

    @sync_to_async
    def get_user_from_token(self, token):
        """Decode JWT token and retrieve the user."""
        try:
            payload = decode_token(token)
            user_id = payload.get("id")
            return User.objects.get(id=user_id)
        except (jwt.ExpiredSignatureError, jwt.DecodeError, User.DoesNotExist):
            return AnonymousUser()
