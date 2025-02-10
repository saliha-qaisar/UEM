from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item import Item
from inventories.enums import ITEM_STATUS_CHOICES, ItemStatus, SoftDeleteStatus


class ItemInstance(Timestamp):
    """
    Model representing a item instance.
    """

    serial_number = models.CharField(max_length=100, unique=True)
    warranty = models.DateField()
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='instances')
    status = models.CharField(
        max_length=100, choices=ITEM_STATUS_CHOICES, default=ItemStatus.UNASSIGNED
    )

    def is_soft_deleted(self):
        """
        Check if the item instance has been accepted for soft deletion.
        """
        return self.soft_delete_requests.filter(
            status=SoftDeleteStatus.APPROVED
        ).exists()

    class Meta:
        ordering = ["-created_at"]
