from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async

from users.enums import UserTypes
from jobs.models import Job


class JobLocationTrackingPermissionMiddleware(BaseMiddleware):
    """Middleware to enforce permission checks for job location tracking WebSocket connections."""

    async def __call__(self, scope, receive, send):
        user = scope.get("user", None)
        job_id = scope["url_route"]["kwargs"]["job_id"]
        permission = False

        if job_id and user and user.is_authenticated:
            permission = await self._has_permission(user, job_id)

        if not permission:
            await send({"type": "websocket.close", "code": 403})
            return

        scope["job_id"] = job_id
        return await super().__call__(scope, receive, send)

    @database_sync_to_async
    def _has_permission(self, user, job_id):
        try:
            job = (
                Job.objects.select_related("client")
                .prefetch_related("employees")
                .get(id=job_id)
            )
            user_type = user._get_user_type()

            if user_type in [
                UserTypes.SUPER_ADMIN.value,
                UserTypes.SUPERVISOR.value,
            ]:
                return True
            elif user_type == UserTypes.CLIENT.value:
                return job.client.id == user.id
            elif user_type == UserTypes.EMPLOYEE.value:
                return job.employees.filter(id=user.id).exists()

            return False

        except Exception:
            return False
