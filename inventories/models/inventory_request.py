from django.db import models

from users.models.timestamp import Timestamp
from jobs.models import Job
from users.models import Employee, Coordinator

from inventories.enums import (
    InventoryRequestStatus,
    INVENTORY_REQUEST_STATUS_CHOICES,
    DeliveryMode,
    DELIVERY_MODE_CHOICES,
)
from inventories.models.status_history_mixin import StatusHistoryMixin


class InventoryRequest(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory request submitted by a worker for a job.
    """

    job = models.ForeignKey(
        Job, on_delete=models.CASCADE, related_name="inventory_requests"
    )
    worker = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="inventory_requests"
    )
    status = models.CharField(
        max_length=20,
        choices=INVENTORY_REQUEST_STATUS_CHOICES,
        default=InventoryRequestStatus.PENDING_PAYMENT.value,
    )
    delivery_mode = models.CharField(
        max_length=20,
        choices=DELIVERY_MODE_CHOICES,
        default=DeliveryMode.SELF_PICK_UP.value,
    )
    approved_by = models.ForeignKey(
        Coordinator,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_inventory_requests",
    )

    def __str__(self):
        return f"Request {self.id} - Job: {self.job.id} - Status: {self.status}"
