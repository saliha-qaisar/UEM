import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer

from users.utils import clean_error_message

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)


class JobRequestConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        try:
            self.user = self.scope["user"]

            self.group_name = f"worker_{self.user.id}"

            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()
            logger.info(f"[CONNECT] Job Request Consumer | user: {self.user.id}")
        except Exception as e:
            err_message = clean_error_message(str(e))
            user_id = getattr(getattr(self, "user", None), "id", None)

            logger.exception(
                f"[CONNECT ERROR] Job Request Consumer | user: {user_id} | error: {err_message}"
            )
            await self.close(code=400)
            return

    async def disconnect(self, code):
        try:
            user_id = getattr(getattr(self, "user", None), "id", None)
            logger.info(f"[DISCONNECT] Job Request Consumer | user: {user_id}")
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        except Exception as e:
            err_message = clean_error_message(str(e))
            user_id = getattr(getattr(self, "user", None), "id", None)
            logger.info(
                f"[DISCONNECT ERROR] Job Request Consumer | user: {user_id} | error: {err_message}"
            )

    async def send_error(self, msg):
        await self.send(json.dumps({"type": "error", "data": {"message": msg}}))

    async def broadcast_job_request_handler(self, event):
        try:
            payload = event.copy()

            payload = {"type": "broadcast_job_request", "data": payload.get("data", {})}

            await self.send(text_data=json.dumps(payload))
            logger.info(f"[BROADCAST] Job Request Consumer | user: {self.user.id}")
        except Exception as e:
            err_message = clean_error_message(str(e))
            logger.exception(
                f"[BROADCAST ERROR] Job Request Consumer | user: {self.user.id} | error: {err_message}"
            )
            err_message = (
                f"An error occurred while broadcasting job request. {err_message}."
            )
            await self.send_error(err_message)
