from django.db import models
from users.models.timestamp import Timestamp


class Notification(Timestamp):
    recipient = models.ForeignKey(
        "users.BaseUser", on_delete=models.CASCADE, related_name="notifications"
    )
    message = models.TextField()
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.recipient}"
