from django.db import models

from users.models.timestamp import Timestamp

from users.models import Coordinator


from inventories.enums import InventoryReturnStatus, INVENTORY_RETURN_STATUS_CHOICES
from inventories.models.status_history_mixin import StatusHistoryMixin
from inventories.models import InventoryRequest


class InventoryReturnRequest(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory return request submitted by a worker for a job.
    """

    inventory_request = models.ForeignKey(
        InventoryRequest,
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
        return f"Request {self.id} - Inventory Request: {self.inventory_request.id} - Status: {self.status} -processed By: {self.processed_by.first_name}"
