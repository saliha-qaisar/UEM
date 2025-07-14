from django.db import models

from users.models.timestamp import Timestamp


class Notification(Timestamp):
    recipient = models.ForeignKey(
        "users.BaseUser", on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    type = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    data_id = models.CharField(max_length=255, null=True, blank=True)

    def __str__(self):
        return f"Notification for {self.recipient} of type {self.type}"
