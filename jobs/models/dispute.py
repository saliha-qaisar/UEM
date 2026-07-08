from django.db import models
from django.contrib.contenttypes.fields import GenericRelation
from django.core.exceptions import ValidationError
from django.utils.timezone import now

from users.models.timestamp import Timestamp
from .media import Media
from inventories.enums import InventoryRequestStatus

from jobs.enums import (
    DisputeReason,
    DISPUTE_REASON_CHOICES,
    DisputeStatus,
    DISPUTE_STATUS_CHOICES,
    MediaType,
    DisputeType,
    DISPUTE_TYPE_CHOICES,
    AddsOnStatus,
    JobStatus,
)
from django.contrib.contenttypes.fields import GenericRelation


class Dispute(Timestamp):
    """
    Model representing a Dispute.
    """

    job = models.ForeignKey("Job", on_delete=models.CASCADE, related_name="disputes")
    job_adds_on_request = models.ForeignKey(
        "JobAddsOnRequest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="disputes",
    )
    inventory_request = models.ForeignKey(
        "inventories.InventoryRequest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="disputes",
    )
    resolved_by = models.ForeignKey(
        "users.Coordinator", null=True, blank=True, on_delete=models.SET_NULL
    )

    resolved_at = models.DateTimeField(null=True, blank=True)
    coordinator_remarks = models.TextField(null=True, blank=True)

    reason = models.CharField(
        max_length=30,
        choices=DISPUTE_REASON_CHOICES,
        default=DisputeReason.WORKER_NOT_ARRIVED.value,
    )
    description = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=30,
        choices=DISPUTE_STATUS_CHOICES,
        default=DisputeStatus.ACTIVE.value,
    )
    media = GenericRelation(Media, related_query_name="disputes")

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        super().clean()

        if self.job and not self.job.status in [
            JobStatus.COMPLETED.value,
            JobStatus.CANCELLED.value,
        ]:
            raise ValidationError(
                "Dispute can only be raised against a Service that is Completed or Cancelled."
            )

        if self.reason == DisputeReason.ADD_ONS.value and not self.job_adds_on_request:
            raise ValidationError(
                "You must provide a add_ons request if the selected dispute reason is Add_ons."
            )

        if self.reason == DisputeReason.INVENTORY.value and not self.inventory_request:
            raise ValidationError(
                "You must provide an inventory request if the selected dispute reason is Inventory."
            )

        if self.reason == DisputeReason.OTHER.value and not self.description:
            raise ValidationError(
                "You must provide description if the selected dispute reason is Other."
            )

    def save(self, *args, **kwargs):
        self.full_clean()

        if self.status == DisputeStatus.RESOLVED.value:
            if not self.resolved_at:
                self.resolved_at = now()
                print("I got called")
        else:
            self.resolved_at = None
            self.resolved_by = None

        return super().save(*args, **kwargs)

    def __str__(self):
        """
        String representation of the Dispute object.
        """

        job_type = (
            self.job.segregation_type.category.parent_category.name
            if self.job
            and self.job.segregation_type
            and self.job.segregation_type.category
            and self.job.segregation_type.category.parent_category
            and self.job.segregation_type.category.parent_category.name
            else "Unknown Job Type"
        )

        return f"{job_type} - Dispute ID {self.id} - {self.created_at} - Status: {self.status}"
