import uuid

from django.db import models
from django.utils import timezone


class UserToken(models.Model):
    user = models.ForeignKey(
        "BaseUser", related_name="tokens", on_delete=models.CASCADE
    )
    token = models.CharField(max_length=256, unique=True, default=uuid.uuid4)
    created_at = models.DateTimeField(auto_now_add=True)
    expired_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def expire(self):
        self.is_active = False
        self.expired_at = timezone.now()
        self.save()

    def __str__(self):
        return f"Token {self.token} for user {self.user.email} and Name is {self.user.first_name} {self.user.last_name}"
