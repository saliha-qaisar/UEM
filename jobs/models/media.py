import os
from django.db import models
from django.forms import ValidationError
from users.models.timestamp import Timestamp
from PIL import Image
import magic
from moviepy.video.io.VideoFileClip import VideoFileClip
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class Media(Timestamp):
    """
    Model to store all image/video attachments.
    """

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    media = models.FileField(upload_to="media/", max_length=1000)
    oss_object_key = models.CharField(
        max_length=500, default="Null"
    )  # Path in OSS Bucket
    upload_at = models.DateTimeField(auto_now_add=True)
    upload_by = models.ForeignKey(
        "users.BaseUser",
        on_delete=models.SET_NULL,
        null=True,
        related_name="media_upload",
    )
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        """
        String representation of the Attachment object.
        """

        return f"{os.path.basename(self.media.name)} for {self.content_type}"
