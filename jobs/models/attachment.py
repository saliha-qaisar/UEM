import os
from django.db import models
from django.forms import ValidationError

from jobs.models.job import Job
from users.models import Timestamp


def validate_media_type(value):
    """
    Validates the uploaded file type for allowed image and video formats.
    """
    allowed_image_types = ["image/jpeg", "image/png"]
    allowed_video_types = ["video/mp4"]

    if value.content_type not in allowed_image_types + allowed_video_types:
        raise ValidationError(
            "Unsupported file type. Only images and videos are allowed."
        )


class Attachment(Timestamp):
    """
    Model to store all image/video attachments.
    """

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="attachments")
    media = models.FileField(upload_to="attachments/", validators=[validate_media_type])
    upload_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """
        String representation of the Attachment object.
        """
