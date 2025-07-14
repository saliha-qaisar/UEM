import uuid

from django.db import models

from inventories.enums import ITEM_STATUS_CHOICES, ItemStatus
from inventories.models.batch import Batch
from users.models.timestamp import Timestamp


class ItemInstance(Timestamp):
    """
    Model representing a item instance.
    """

    serial_number = models.UUIDField(default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name="instances")
    status = models.CharField(
        max_length=100, choices=ITEM_STATUS_CHOICES, default=ItemStatus.UNASSIGNED
    )

    class Meta:
        ordering = ["-created_at"]
