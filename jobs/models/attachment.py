import os
import json
from django.db import models
from django.forms import ValidationError
from django.contrib.postgres.fields import JSONField
from jobs.models.job import Job
from users.models.timestamp import Timestamp
from PIL import Image
import mimetypes
import magic
from moviepy.video.io.VideoFileClip import VideoFileClip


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
        related_name="attachments",
    )
    category = models.ForeignKey(
        "Category", on_delete=models.CASCADE, null=True, blank=True
    )
    metadata = models.JSONField(default=dict, blank=True)  # Store metadata

    def __str__(self):
        """
        String representation of the Attachment object.
        """
        return f"{os.path.basename(self.media.name)} for {self.job if self.job else self.category}"

    def clean_media(self):
        media = self.cleaned_data.get("media")
        if media.content_type not in ["image/jpeg", "image/png", "video/mp4"]:
            raise ValidationError("Unsupported file type.")
        return media

    def extract_metadata(self):
        """
        Extract metadata based on file type (image/video).
        """
        # Read first 2048 bytes to detect MIME type
        mime = magic.Magic(mime=True)
        self.media.seek(0)  # Ensure we read from the beginning
        metadata = {
            "file_size": self.media.size,
            "mime_type": mime.from_buffer(self.media.read(2048)),
        }
        self.media.seek(0)  # Reset file pointer

        # Extract metadata for images
        if self.media.name.lower().endswith((".jpg", ".jpeg", ".png")):
            try:
                with Image.open(self.media) as img:
                    metadata["width"], metadata["height"] = img.size
            except Exception:
                metadata["width"], metadata["height"] = None, None

        # Extract metadata for videos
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
                clip.close()  # Ensure the file is properly closed
            except Exception:
                metadata["duration"], metadata["width"], metadata["height"] = (
                    None,
                    None,
                    None,
                )

        self.metadata = metadata

    def clean(self):
        if self.job is None and self.category is None:
            raise ValidationError("Job or Category is required.")
        return super().clean()

    def save(self, *args, **kwargs):
        """
        Override save to populate metadata before saving.
        """
        self.extract_metadata()
        super().save(*args, **kwargs)
