import json

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import AnonymousUser

from notifications.models import Notification


class JobConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Authenticate user and send unread notifications."""
        self.user_id = self.scope["url_route"]["kwargs"]["user_id"]
        self.user = self.scope.get("user", None)

        if (
            not self.user
            or isinstance(self.user, AnonymousUser)
            or str(self.user.id) != self.user_id
        ):
            await self.close()
            return

        await self.accept()

    async def disconnect(self, close_code):
        """Disconnect WebSocket connection."""
        print(f"WebSocket disconnected with code {close_code}")

    async def receive(self, text_data):
        """Handle messages from the frontend and return unread notifications."""
        data = json.loads(text_data)
        action = data.get("action")

        if action == "get_unread_notifications":
            await self.send_unread_notifications()

    async def send_unread_notifications(self):
        """Fetch unread notifications, send them, and mark them as read."""
        notifications = await self.get_unread_notifications()
        if notifications:
            await self.send(text_data=json.dumps({"notifications": notifications}))
            await self.mark_notifications_as_read()

    @sync_to_async
    def get_unread_notifications(self):
        """Fetch unread notifications for the user."""
        return list(
            Notification.objects.filter(
                recipient_id=self.user_id, is_read=False
            ).values("id", "message", "is_read")
        )

    @sync_to_async
    def mark_notifications_as_read(self):
        """Mark unread notifications as read."""
        Notification.objects.filter(recipient_id=self.user_id, is_read=False).update(
            is_read=True
        )
