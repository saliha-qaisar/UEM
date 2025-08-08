from django.db import models

from inventories.enums import INVENTORY_RETURN_STATUS_CHOICES, InventoryReturnStatus
from inventories.models.item_assignment import ItemAssignment
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models import Coordinator
from users.models.timestamp import Timestamp


class InventoryReturnRequest(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory return request submitted by a worker for a job.
    """

    item_assignment = models.ForeignKey(
        ItemAssignment,
        on_delete=models.CASCADE,
        related_name="inventory_return_requests",
    )

    status = models.CharField(
        max_length=20,
        choices=INVENTORY_RETURN_STATUS_CHOICES,
        default=InventoryReturnStatus.PENDING.value,
    )

    processed_by = models.ForeignKey(
        Coordinator,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_return_requests",
    )

    notes = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"Request {self.id} - Inventory Request: {self.item_assignment.id} - Status: {self.status}"
