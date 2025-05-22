from django.db import models
from django.core.validators import MinValueValidator
from django.forms import ValidationError

from jobs.enums.job_status import JobStatus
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
    employee = models.ForeignKey(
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

    def __str__(self):
        return f"Request {self.id} - Job: {self.job.id} - Status: {self.status}"

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def clean(self):
        if (
            self.delivery_mode == DeliveryMode.SELF_PICK_UP.value
            and self.job.status
            in [
                JobStatus.IN_PROGRESS,
                JobStatus.COMPLETED,
                JobStatus.EMPLOYEE_ARRIVING,
                JobStatus.CANCELLED,
            ]
            and self.status != InventoryRequestStatus.REJECTED.value
        ):
            raise ValidationError("Self Pick Up  is not valid for active jobs.")
        return super().clean()
