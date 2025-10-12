from urllib.parse import parse_qs
from django.contrib.auth.models import AnonymousUser
from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async

from users.models import (
    BaseUser,
    Client,
    Employee,
    Coordinator,
    ServiceProvider,
    UserToken,
)
from users.enums import UserTypes
from users.utils import decode_token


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
            await send({"type": "websocket.close", "code": 403})
            return

        return await super().__call__(scope, receive, send)

    @database_sync_to_async
    def get_user_from_token(self, token):
        """Decode JWT token and retrieve the user."""
        try:
            payload = decode_token(token)
            user_id = payload.get("id")
            user = BaseUser.objects.get(id=user_id)
            if user._get_user_type() == UserTypes.CLIENT:
                user = Client.objects.get(id=user_id)
            elif user._get_user_type() == UserTypes.EMPLOYEE:
                user = Employee.objects.get(id=user_id)
            elif user._get_user_type() in [
                UserTypes.COORDINATOR,
                UserTypes.FINANCE_MANAGER,
                UserTypes.INVENTORY_MANAGER,
                UserTypes.HR,
                UserTypes.SUPERVISOR,
                UserTypes.SUPER_ADMIN,
            ]:
                user = Coordinator.objects.get(id=user_id)
            elif user._get_user_type() == UserTypes.SERVICE_PROVIDER:
                user = ServiceProvider.objects.get(id=user_id)

            user_token = UserToken.objects.filter(
                user=user, token=token, is_active=True
            ).first()

            if not user_token or token != user_token.token:
                return AnonymousUser()

            return user
        except Exception:
            return AnonymousUser()
