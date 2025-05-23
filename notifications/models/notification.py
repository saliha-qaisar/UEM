from django.db import models
from users.models.timestamp import Timestamp
from django.db.models.signals import post_save
from django.dispatch import receiver
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import json

# User = get_user_model()


class Notification(Timestamp):
    recipient = models.ForeignKey(
        "users.BaseUser", on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=100, null=True, blank=True)
    url = models.CharField(max_length=100, null=True, blank=True)
    module = models.CharField(max_length=100, null=True, blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.recipient}"


@receiver(post_save, sender=Notification)
def notification_created(sender, instance, created, **kwargs):
    """Signal handler to send notification to user when a new notification is created"""
    if created:  # Only send on new notification creation
        channel_layer = get_channel_layer()
        user_group_name = f"user_{instance.recipient.id}_notifications"

        # Send the notification to the user's group
        async_to_sync(channel_layer.group_send)(
            user_group_name, {"type": "notify", "notifications": [instance.to_dict()]}
        )
        print(f"Notification sent to {user_group_name}")
