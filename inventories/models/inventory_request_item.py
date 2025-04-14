from django.db import models

from users.models.timestamp import Timestamp


from inventories.enums import (
    InventoryRequestStatus,
    INVENTORY_REQUEST_STATUS_CHOICES,
)
from inventories.models.status_history_mixin import StatusHistoryMixin
from inventories.models import InventoryRequest, ItemInstance


class InventoryRequestItem(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory request submitted by a worker for a job.
    """

    inventory_request = models.ForeignKey(
        InventoryRequest,
        on_delete=models.CASCADE,
        related_name="inventory_request_items",
    )

    item_instance = models.ForeignKey(
        ItemInstance, on_delete=models.CASCADE, related_name="inventory_request_items"
    )

    status = models.CharField(
        max_length=20,
        choices=INVENTORY_REQUEST_STATUS_CHOICES,
        default=InventoryRequestStatus.PENDING_PAYMENT.value,
    )

    def __str__(self):
        return f"Request {self.inventory_request.id} - Instance: {self.item_instance.id} - Status: {self.status}"
