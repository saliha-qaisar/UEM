from django.db import models
from django.core.validators import MinValueValidator
from django.forms import ValidationError

from users.models.timestamp import Timestamp
from jobs.models import Job

from jobs.enums import (
    RefundReason,
    RefundType,
    RefundStatus,
    REFUND_REASON_CHOICES,
    REFUND_TYPE_CHOICES,
    REFUND_STATUS_CHOICES,
)
from jobs.enums import AddsOnType


class Refund(Timestamp):
    """
    Model representing a refund record (inventory, service, additional service, or full job).
    """

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="refund_job")

    item_assignment = models.OneToOneField(
        'inventories.ItemAssignment',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="refund_items",
    )

    adds_on_request = models.ForeignKey(
        "jobs.JobAddsOnRequest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="refund_additional_services",
    )

    refund_type = models.CharField(max_length=30, choices=REFUND_TYPE_CHOICES)

    refund_reason = models.CharField(
        max_length=50, choices=REFUND_REASON_CHOICES, null=True, blank=True
    )

    reason = models.TextField(
        null=True, blank=True, help_text="Required when refund_reason is OTHER"
    )

    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )

    status = models.CharField(
        max_length=20, choices=REFUND_STATUS_CHOICES, default=RefundStatus.PENDING.value
    )

    processed_by_coordinator = models.ForeignKey(
        'users.Coordinator',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_refunds_as_coordinator",
    )

    def __str__(self):
        return f"Refund {self.id} - Job {self.job.id} - {self.refund_type}"

    def clean(self):

        if self.refund_type == RefundType.INVENTORY.value and not self.item_assignment:
            raise ValidationError("Inventory refund must be tied to an ItemAssignment.")

        if self.refund_type == RefundType.SERVICE.value:
            if not self.adds_on_request:
                raise ValidationError(
                    "Service refund must be tied to a JobAddsOnRequest."
                )
            if self.adds_on_request.adds_on_type != AddsOnType.SERVICES.value:
                raise ValidationError(
                    "Service refund must be tied to a SERVICES add-on request."
                )

        if self.refund_type == RefundType.FULL_JOB.value and (
            self.item_assignment or self.adds_on_request
        ):
            raise ValidationError(
                "Full job refund cannot be tied to specific items or services."
            )

        if self.refund_reason == RefundReason.OTHER.value and not self.reason:
            raise ValidationError(
                "Reason field is required when refund_reason is OTHER."
            )

        return super().clean()
