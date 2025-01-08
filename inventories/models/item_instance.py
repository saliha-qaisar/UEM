from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item import Item
from inventories.enums.item_status import ITEM_STATUS_CHOICES


class ItemInstance(Timestamp):
    """
    Model representing a item instance.
    """

    serial_number = models.CharField(max_length=100, unique=True)
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='instances')
    status = models.CharField(max_length=100, choices=ITEM_STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]
