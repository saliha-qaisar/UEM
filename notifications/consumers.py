import json
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import AnonymousUser
from notifications.models import Notification
from asgiref.sync import sync_to_async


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

        await self.channel_layer.group_add(self.user_group_name, self.channel_name)

        await self.accept()

    @property
    def user_group_name(self):
        return f"user_{self.user_id}_notifications"

    async def disconnect(self, close_code):
        """Disconnect WebSocket connection."""
        await self.channel_layer.group_discard(self.user_group_name, self.channel_name)
        print(f"WebSocket disconnected with code {close_code}")

    async def receive(self, text_data):
        """Handle messages from the frontend."""
        data = json.loads(text_data)
        action = data.get("action")

        if action == "get_unread_notifications":
            await self.send_unread_notifications()
        elif action == "mark_as_read":
            notification_id = data.get("notification_id")
            if notification_id:
                await self.mark_notification_as_read(notification_id)
            else:
                await self.mark_all_as_read()

    async def notify(self, event):
        """Send notifications to the WebSocket."""
        notifications = event["notifications"]
        await self.send(text_data=json.dumps({"notifications": notifications}))
        print(f"Notification pushed to user {self.user_id}")

    async def send_unread_notifications(self):
        """Fetch unread notifications and send them."""
        notifications = await self.get_unread_notifications()
        if notifications:
            await self.send(text_data=json.dumps({"notifications": notifications}))

    @sync_to_async
    def get_unread_notifications(self):
        """Fetch unread notifications for the user."""
        return list(
            Notification.objects.filter(
                recipient_id=self.user_id, is_read=False
            ).values("id", "message", "is_read", "title", "url", "module", "created_at")
        )

    @sync_to_async
    def mark_notification_as_read(self, notification_id):
        """Mark a specific notification as read."""
        Notification.objects.filter(
            id=notification_id, recipient_id=self.user_id
        ).update(is_read=True)

    @sync_to_async
    def mark_all_as_read(self):
        """Mark all notifications as read."""
        Notification.objects.filter(recipient_id=self.user_id, is_read=False).update(
            is_read=True
        )
