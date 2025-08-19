from django.db import models
from django.contrib.contenttypes.fields import GenericRelation
from django.core.exceptions import ValidationError

# from rest_framework.exceptions import ValidationError
from django.utils.timezone import now


from users.models.timestamp import Timestamp


from .media import Media
from jobs.enums import (
    DisputeReason,
    DISPUTE_REASON_CHOICES,
    DisputeStatus,
    DISPUTE_STATUS_CHOICES,
    MediaType,
    DisputeSeverity,
    DISPUTE_SEVERITY_CHOICES,
    DisputeType,
    DISPUTE_TYPE_CHOICES,
)


class Dispute(Timestamp):
    """
    Model representing a Dispute.
    """

    job = models.ForeignKey("Job", on_delete=models.CASCADE, related_name="disputes")
    # job_adds_on_request = models.ForeignKey("JobAddsOnRequest", null=True, blank=True, on_delete=models.SET_NULL)  # new
    # inventory_request = models.ForeignKey(
    #     "inventories.InventoryRequest",
    #     null=True,
    #     blank=True,
    #     on_delete=models.CASCADE,
    #     related_name="inventory_disputes",
    # )

    reason = models.CharField(
        max_length=30,
        choices=DISPUTE_REASON_CHOICES,
        default=DisputeReason.WORKER_NOT_ARRIVED.value,
    )
    other_reason = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=30,
        choices=DISPUTE_STATUS_CHOICES,
        default=DisputeStatus.PENDING.value,
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    coordinator_remarks = models.TextField(null=True, blank=True)

    # resolved_by = models.ForeignKey("users.Coordinator", null=True, blank=True, on_delete=models.SET_NULL)  # new
    # severity = models.CharField(max_length=30, choices=DISPUTE_SEVERITY_CHOICES, default=DisputeSeverity.LOW.value)  # new
    # dispute_type = models.CharField(max_length=30, choices=DISPUTE_TYPE_CHOICES, default=DisputeType.SERVICE.value)  # new

    dispute_attachment_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="dispute_attachment_media",
        related_name="dispute_attachment_media",
        limit_choices_to={"media_type": MediaType.DISPUTE},
    )

    def clean(self):
        """
        Ensure that other_reason is provided if selected reason is Other.
        """

        if self.reason == DisputeReason.OTHER.value and not self.other_reason:
            raise ValidationError(
                {
                    "other_reason": "You must provide details if selected reason is Other."
                }
            )

        return super().clean()

    def save(self, *args, **kwargs):
        if self.status == DisputeStatus.RESOLVED.value:
            if not self.resolved_at:
                self.resolved_at = now()
        else:
            self.resolved_at = None

        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """
        String representation of the Dispute object.
        """

        client_name = (
            f'{self.job.client.first_name} {self.job.client.last_name}'
            if self.job.client
            else 'Unknown Client'
        )

        return f'Dispute {self.id} for Job {self.job.id} by Client {client_name} - Status: {self.status}'
