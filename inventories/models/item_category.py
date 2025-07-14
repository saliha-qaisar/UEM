from django.db import models

from users.models.timestamp import Timestamp


class ItemCategory(Timestamp):
    """
    Model representing a item category.
    """

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)

    class Meta:
        verbose_name = "Item Category"
        verbose_name_plural = "Item Categories"
        ordering = ["-created_at"]
