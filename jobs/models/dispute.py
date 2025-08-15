from django.db import models
from django.contrib.contenttypes.fields import GenericRelation


from users.models.timestamp import Timestamp
from .media import Media
from jobs.enums import (
    DisputeReason,
    DISPUTE_REASON_CHOICES,
    DisputeStatus,
    DISPUTE_STATUS_CHOICES,
    MediaType,
)


class Dispute(Timestamp):
    """
    Model representing a Dispute.
    """

    job = models.ForeignKey("Job", on_delete=models.CASCADE, related_name="disputes")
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

    dispute_attachment_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="dispute_attachment_media",
        related_name="dispute_attachment_media",
        limit_choices_to={"media_type": MediaType.DISPUTE},
    )
