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


from jobs.models import Job, JobEmployee
from django.db import transaction
from jobs.enums import EmployeeJobStatus
from users.enums import UserTypes


class JobEmployeeNotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user_id = self.scope["url_route"]["kwargs"]["user_id"]
        self.user = self.scope.get("user", None)

        if (
            not self.user
            or isinstance(self.user, AnonymousUser)
            or await sync_to_async(self.user._get_user_type)()
            not in [
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
            ]
            or str(self.user.id) != self.user_id
        ):
            await self.close(code=403)
            return

        self.group_name = f"employee_{self.user.id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        print(f"WebSocket connected for employee {self.user.id}")

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)
        print(f"WebSocket disconnected for employee {self.user.id}")

    async def receive(self, text_data=None, bytes_data=None):
        data = json.loads(text_data)

        action = data.get("action", None)
        job_id = data.get("job_id", None)

        if action == "accept" and job_id:
            success = await self.change_job_employee_status(
                job_id, self.user, EmployeeJobStatus.EMPLOYEE_ACCEPTED.value
            )
        elif action == "reject" and job_id:
            success = await self.change_job_employee_status(
                job_id, self.user, EmployeeJobStatus.EMPLOYEE_REJECTED.value
            )

    async def send_job_request(self, event):
        payload = event.copy()
        payload.pop("type", None)
        payload["type"] = "job_request"

        await self.send(text_data=json.dumps(payload))

    @sync_to_async
    def change_job_employee_status(self, job_id, employee, status):
        try:
            with transaction.atomic():
                job = Job.objects.get(id=job_id)
                job_emp = JobEmployee.objects.get(
                    job=job,
                    employee=employee,
                )
                job_emp.status = status
                job_emp.save()
                return True
        except Exception as e:
            return False
