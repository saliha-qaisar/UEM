from django.db import models

from inventories.enums import INVENTORY_RETURN_STATUS_CHOICES, InventoryReturnStatus
from inventories.models.inventory_return_request import InventoryReturnRequest
from inventories.models.inventory_request_item import InventoryRequestItem
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models.timestamp import Timestamp


class InventoryReturnItem(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory return request item submitted by a worker for a job.
    """

    inventory_return_request = models.ForeignKey(
        InventoryReturnRequest,
        on_delete=models.CASCADE,
        related_name="inventory_return_items",
    )
    inventory_request_item = models.ForeignKey(
        InventoryRequestItem,
        on_delete=models.CASCADE,
        related_name="inventory_return_items",
    )

    status = models.CharField(
        max_length=20,
        choices=INVENTORY_RETURN_STATUS_CHOICES,
        default=InventoryReturnStatus.PENDING.value,
    )

    def __str__(self):
        return f"Request {self.id} - Inventory Request: {self.inventory_return_request.id} - Status: {self.status} "
