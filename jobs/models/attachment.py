import os
from django.db import models
from django.forms import ValidationError
from jobs.models.job import Job
from users.models.timestamp import Timestamp
from PIL import Image
import magic
from moviepy.video.io.VideoFileClip import VideoFileClip
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class Attachment(Timestamp):
    """
    Model to store all image/video attachments.
    """

    job = models.ForeignKey(
        Job, on_delete=models.CASCADE, related_name="attachments", null=True, blank=True
    )
    media = models.FileField(upload_to="attachments/")
    upload_at = models.DateTimeField(auto_now_add=True)
    upload_by = models.ForeignKey(
        "users.BaseUser",
        on_delete=models.SET_NULL,
        null=True,
        related_name="attachments_upload",
    )
    category = models.ForeignKey(
        "Category", on_delete=models.CASCADE, null=True, blank=True
    )
    service_provider = models.ForeignKey(
        "users.ServiceProvider",
        on_delete=models.CASCADE,
        related_name="attachments",
        null=True,
        blank=True,
    )
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        """
        String representation of the Attachment object.
        """
        target = (
            self.job
            if self.job
            else (self.service_provider if self.service_provider else self.category)
        )
        return f"{os.path.basename(self.media.name)} for {target}"

    def clean_media(self):
        media = self.cleaned_data.get("media")
        if media.content_type not in [
            "image/jpeg",
            "image/png",
            "video/mp4",
            "application/pdf",
        ]:
            raise ValidationError("Unsupported file type.")
        return media

    def extract_metadata(self):
        """
        Extract metadata based on file type (image/video).
        """
        mime = magic.Magic(mime=True)
        self.media.seek(0)
        metadata = {
            "file_size": self.media.size,
            "mime_type": mime.from_buffer(self.media.read(2048)),
        }
        self.media.seek(0)

        if self.media.name.lower().endswith((".jpg", ".jpeg", ".png")):
            try:
                with Image.open(self.media) as img:
                    metadata["width"], metadata["height"] = img.size
            except Exception:
                metadata["width"], metadata["height"] = None, None

        elif self.media.name.lower().endswith(".mp4"):
            try:
                clip = VideoFileClip(self.media.path)
                metadata.update(
                    {
                        "duration": clip.duration,
                        "width": clip.size[0],
                        "height": clip.size[1],
                    }
                )
                clip.close()
            except Exception:
                metadata["duration"], metadata["width"], metadata["height"] = (
                    None,
                    None,
                    None,
                )

        self.metadata = metadata

    def clean(self):
        if (self.job and self.service_provider and self.category) or (
            not self.job and not self.service_provider and not self.category
        ):
            raise ValidationError(
                "Exactly one of 'Job', 'Employee' or 'Category' is required."
            )
        if (
            self.service_provider is None
            and self.media.content_type == "application/pdf"
        ):
            raise ValidationError("PDF is only allowed in case of Employee")
        return super().clean()

    def save(self, *args, **kwargs):
        """
        Override save to populate metadata before saving.
        """
        self.extract_metadata()
        super().save(*args, **kwargs)
