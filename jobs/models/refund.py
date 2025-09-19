from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError

from users.models.timestamp import Timestamp
from jobs.models import Job

from jobs.enums import (
    RefundReason,
    RefundType,
    RefundStatus,
    REFUND_REASON_CHOICES,
    REFUND_TYPE_CHOICES,
    REFUND_STATUS_CHOICES,
    JobStatus,
    RefundItemType,
    REFUND_ITEM_TYPE_CHOICES,
)
from jobs.enums import AddsOnType
from inventories.models.status_history_mixin import StatusHistoryMixin


class Refund(Timestamp, StatusHistoryMixin):
    """
    Model representing a refund initiated against a job.
    """

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="refunds")
    initiated_by = models.ForeignKey(
        "users.Coordinator",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="initiated_refunds",
    )

    reason = models.CharField(
        max_length=30,
        choices=REFUND_REASON_CHOICES,
        default=RefundReason.CANCELLED_JOB.value,
    )
    description = models.TextField(null=True, blank=True)

    type = models.CharField(
        max_length=30, choices=REFUND_TYPE_CHOICES, default=RefundType.SERVICE.value
    )
    status = models.CharField(
        max_length=30, choices=REFUND_STATUS_CHOICES, default=RefundStatus.PENDING.value
    )

    def __str__(self):
        return f"Refund: {self.id} - Job: {self.job.id} - Type: {self.type}"

    def clean(self):
        super().clean()

        if self.job and not self.job.status in [
            JobStatus.COMPLETED.value,
            JobStatus.CANCELLED.value,
            JobStatus.DISPUTED.value,
        ]:
            raise ValidationError(
                "Refund can only be initiated against a Job that is Completed, Disputed, or Cancelled."
            )

        if self.reason == RefundReason.OTHER.value and not self.description:
            raise ValidationError(
                "You must provide description if the selected refund reason is Other."
            )


class RefundItem(Timestamp):
    """
    Model representing a refund item tied to a specific job request.
    Job Requests:
        1. Service Request (Job Itself)
        2. Inventory Request
        3. Adds On Request
    """

    refund = models.ForeignKey(Refund, on_delete=models.CASCADE, related_name="items")
    job = models.ForeignKey(
        Job,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="refund_items",
    )
    job_adds_on_request = models.ForeignKey(
        "JobAddsOnRequest",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="refund_items",
    )
    inventory_request = models.ForeignKey(
        "inventories.InventoryRequest",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="refund_items",
    )
    charge_id = models.CharField(max_length=255)

    type = models.CharField(
        max_length=30,
        choices=REFUND_ITEM_TYPE_CHOICES,
        default=RefundType.SERVICE.value,
    )

    original_amount = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    refund_amount = models.FloatField(default=0, validators=[MinValueValidator(0.0)])

    def clean(self):
        super().clean()

        if self.refund_amount > self.original_amount:
            raise ValidationError("Refund amount cannot exceed the original amount.")

        set_fields = [
            bool(self.job),
            bool(self.job_adds_on_request),
            bool(self.inventory_request),
        ]

        if sum(set_fields) != 1:
            raise ValidationError(
                "A refund item must be tied to exactly one of service, adds on, or inventory request."
            )

        if sum(set_fields) == 0:
            raise ValidationError(
                "A refund item must be tied to one of service, adds on, or inventory request."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class RefundItemInstance(Timestamp):
    """
    Model representing a refund item instance tied to a specific assigned inventory request item (used/unused).
    """

    refund_item = models.ForeignKey(
        RefundItem, on_delete=models.CASCADE, related_name="instances"
    )
    item_assignment = models.ForeignKey(
        "inventories.ItemAssignment",
        on_delete=models.CASCADE,
        related_name="refund_item_instances",
    )

    original_amount = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    refund_amount = models.FloatField(default=0, validators=[MinValueValidator(0.0)])

    barcode = models.CharField(max_length=50)

    def clean(self):
        super().clean()

        if not self.refund_item.inventory_request:
            raise ValidationError(
                "RefundItemInstance can only be created for RefundItems tied to an InventoryRequest."
            )

        if self.refunded_amount > self.original_amount:
            raise ValidationError("Refund amount cannot exceed the original amount.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
