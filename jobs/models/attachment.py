import os
from django.db import models
from django.forms import ValidationError

from jobs.models.job import Job
from users.models import Timestamp


class Attachment(Timestamp):
    """
    Model to store all image/video attachments.
    """

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="attachments")
    media = models.FileField(upload_to="attachments/")
    upload_at = models.DateTimeField(auto_now_add=True)
    upload_by = models.ForeignKey(
        "users.BaseUser",
        on_delete=models.SET_NULL,
        null=True,
        related_name="attachments",
    )

    def __str__(self):
        """
        String representation of the Attachment object.
        """
        return os.path.basename(self.media.name)

    def clean_media(self):
        media = self.cleaned_data.get("media")
        if media.content_type not in ["image/jpeg", "image/png", "video/mp4"]:
            raise ValidationError("Unsupported file type.")
        return media
