from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from users.models.timestamp import Timestamp


class StatusHistory(Timestamp):
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    status = models.CharField(max_length=100)
    changed_by = models.ForeignKey(
        "users.BaseUser", on_delete=models.SET_NULL, null=True, blank=True
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Status histories"

    def __str__(self):
        return f"{self.content_object} -> {self.status} by {self.changed_by} at {self.changed_at}"
