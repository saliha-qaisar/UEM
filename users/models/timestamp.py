from django.db import models


class Timestamp(models.Model):
    """
    Abstract model to add timestamp fields for tracking creation and modification times.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]
