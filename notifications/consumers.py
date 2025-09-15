import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from asgiref.sync import sync_to_async

from django.contrib.auth.models import AnonymousUser

from users.enums import UserTypes

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)


class WorkerAssignmentNotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user_id = self.scope["url_route"]["kwargs"]["user_id"]
        self.user = self.scope.get("user", None)

        if (
            not self.user
            or isinstance(self.user, AnonymousUser)
            or await database_sync_to_async(self.user._get_user_type)()
            not in [
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
            ]
            or str(self.user.id) != self.user_id
        ):
            await self.close(code=403)
            return

        self.group_name = f"worker_{self.user.id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        logger.info(f"WebSocket connected for worker {self.user.id}")

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)
        logger.info(f"WebSocket disconnected for worker {self.user.id}")

    async def send_job_request(self, event):
        try:
            payload = event.copy()
            payload.pop("type", None)
            payload["type"] = "job_request"

            await self.send(text_data=json.dumps(payload))
            logger.info(
                f"Job {payload.get("data", None)["job"]} request sent to Worker {self.user.id}."
            )
        except Exception as e:
            logger.exception(
                f"Failed to send Job {payload.get("data", None)["job"]} request to Worker {self.user.id}: {str(e)}"
            )
