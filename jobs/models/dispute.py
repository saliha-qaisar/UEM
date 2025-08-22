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
        related_name='disputes',
    )
    inventory_request = models.ForeignKey(
        "inventories.InventoryRequest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='disputes',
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
        default=DisputeStatus.PENDING.value,
    )

    dispute_attachment_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="dispute_attachment_media",
        related_name="dispute_attachment_media",
        limit_choices_to={"media_type": MediaType.DISPUTE},
    )

    def clean(self):
        super().clean()

        if self.job_adds_on_request and self.inventory_request:
            raise ValidationError(
                "Dispute cannot be raised against both job add-on request and inventory request at the same time."
            )

        if not self.inventory_request:
            if (
                Dispute.objects.filter(
                    job=self.job,
                    reason=self.reason,
                    job_adds_on_request=self.job_adds_on_request,
                )
                .exclude(id=self.id)
                .exists()
            ):
                raise ValidationError(
                    "Dispute against this job and job_adds_on_request with this reason already exists."
                    if self.job_adds_on_request
                    else "Dispute against this job with this reason already exists."
                )

        if not self.job_adds_on_request:
            if (
                Dispute.objects.filter(
                    job=self.job,
                    reason=self.reason,
                    inventory_request=self.inventory_request,
                )
                .exclude(id=self.id)
                .exists()
            ):
                raise ValidationError(
                    "Dispute against this job and inventory_request with this reason already exists."
                    if self.inventory_request
                    else "Dispute against this job with this reason already exists."
                )

        if not self.job.status in [
            JobStatus.COMPLETED.value,
            JobStatus.CANCELLED.value,
        ]:
            raise ValidationError(
                {
                    "job": "Dispute can only be raised against a Job that is Completed or Cancelled."
                }
            )

        if self.job_adds_on_request:
            if not self.job.add_on_services.filter(
                id=self.job_adds_on_request.id,
                status__in=[AddsOnStatus.PAID.value],
            ).exists():
                raise ValidationError(
                    {
                        "job_adds_on_request": "Job adds on request must belong to the job and be paid."
                    }
                )

        if self.inventory_request:
            if not self.job.inventory_requests.filter(
                id=self.inventory_request.id,
                status__in=[
                    InventoryRequestStatus.ASSIGNED_WORKER.value,
                    InventoryRequestStatus.RETURNED.value,
                ],
            ).exists():
                raise ValidationError(
                    {
                        "inventory_request": "Inventory request must belong to the job and be assigned to a worker or returned."
                    }
                )

        if self.reason == DisputeReason.OTHER.value and not self.description:
            raise ValidationError(
                {
                    "description": "Dispute with reason 'Other' must include additional details."
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()

        if self.status == DisputeStatus.RESOLVED.value:
            if not self.resolved_at:
                self.resolved_at = now()
        else:
            self.resolved_at = None
            self.resolved_by = None

        return super().save(*args, **kwargs)

    def __str__(self):
        """
        String representation of the Dispute object.
        """

        return f'Dispute {self.id} - Status: {self.status}'
