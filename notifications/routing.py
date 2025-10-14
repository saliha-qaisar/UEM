from django.urls import path
from channels.security.websocket import AllowedHostsOriginValidator
from channels.auth import AuthMiddlewareStack
from notifications.middlewares import (
    WebSocketJWTAuthMiddleware,
    JobLocationTrackingPermissionMiddleware,
    JobRequestPermissionMiddleware,
)
from notifications.consumers import JobLocationTrackingConsumer, JobRequestConsumer

websocket_urlpatterns = [
    path(
        "ws/jobs/<int:job_id>/location-tracking/",
        AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                WebSocketJWTAuthMiddleware(
                    JobLocationTrackingPermissionMiddleware(
                        JobLocationTrackingConsumer.as_asgi()
                    )
                )
            )
        ),
    ),
    path(
        "ws/jobs/get-job-requests/",
        AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                WebSocketJWTAuthMiddleware(
                    JobRequestPermissionMiddleware(JobRequestConsumer.as_asgi())
                )
            )
        ),
    ),
]
