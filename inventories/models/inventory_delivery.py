from django.db import models

from inventories.enums import INVENTORY_DELIVERY_STATUS_CHOICES, InventoryDeliveryStatus
from inventories.models.inventory_request import InventoryRequest
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models import Employee
from users.models.timestamp import Timestamp


class InventoryDelivery(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory delivery submitted by a worker for a job.
    """

    inventory_request = models.ForeignKey(
        InventoryRequest,
        on_delete=models.CASCADE,
        related_name="inventory_deliveries",
    )

    delivery_worker = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="inventory_deliveries"
    )

    status = models.CharField(
        max_length=20,
        choices=INVENTORY_DELIVERY_STATUS_CHOICES,
        default=InventoryDeliveryStatus.ASSIGNED.value,
    )

    def __str__(self):
        return f"Request {self.inventory_request.id} - Employee: {self.delivery_worker.id} - Status: {self.status}"

    class Meta:
        unique_together = ["inventory_request", "delivery_worker"]
        ordering = ["-created_at"]
