from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async

from users.enums import UserTypes


class JobRequestPermissionMiddleware(BaseMiddleware):
    """Middleware to enforce permission checks for job request WebSocket connections."""

    async def __call__(self, scope, receive, send):
        user = scope.get("user", None)

        permission = False

        if user and user.is_authenticated:
            permission = await self._has_permission(user)

        if not permission:
            await send({"type": "websocket.close", "code": 403})
            return

        return await super().__call__(scope, receive, send)

    @database_sync_to_async
    def _has_permission(self, user):
        try:
            user_type = user._get_user_type()
            return user_type in [
                UserTypes.EMPLOYEE.value,
                UserTypes.SERVICE_PROVIDER.value,
            ]
        except Exception:
            return False
