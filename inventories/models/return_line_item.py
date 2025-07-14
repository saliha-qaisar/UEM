from django.db import models

from inventories.enums import REQUEST_CHOICES, RequestStatus
from inventories.models.item_instance import ItemInstance
from inventories.models.return_order import ReturnOrder
from users.models.timestamp import Timestamp


class ReturnLineItem(Timestamp):
    """
    Model representing a return line item.
    """

    reason = models.TextField()
    status = models.CharField(
        max_length=100, choices=REQUEST_CHOICES, default=RequestStatus.PENDING
    )
    item_instance = models.OneToOneField(
        ItemInstance, on_delete=models.CASCADE, related_name="return_line_item"
    )
    return_order = models.ForeignKey(
        ReturnOrder, on_delete=models.CASCADE, related_name="return_line_item"
    )

    class Meta:
        ordering = ["-created_at"]
