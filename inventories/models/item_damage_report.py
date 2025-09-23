from django.db import models
from users.models.timestamp import Timestamp

# from users.models.coordinator import Coordinator
from inventories.models import ItemInstance
from django.contrib.contenttypes.fields import GenericRelation
from inventories.models.status_history_mixin import StatusHistoryMixin
from inventories.enums import DAMAGE_SOURCE_CHOICES
from jobs.models.media import Media
from django.contrib.contenttypes.models import ContentType
from inventories.enums import DamageStatus, DAMAGE_STATUS_CHOICES


class ItemDamageReport(StatusHistoryMixin, Timestamp):
    """
    Model representing a damage report for inventory items.
    Uses StatusHistoryMixin for automatic status tracking and Media model for attachments.
    """

    item_instance = models.ForeignKey(
        ItemInstance,
        on_delete=models.CASCADE,
        related_name="damage_reports",
        help_text="The specific item instance that was damaged",
    )

    damage_source = models.CharField(
        max_length=50,
        choices=DAMAGE_SOURCE_CHOICES,
        help_text="Source/reason for the damage",
    )

    reported_by = models.ForeignKey(
        "users.Coordinator",
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_damages",
        help_text="Coordinator who reported the damage",
    )

    status = models.CharField(
        max_length=20,
        choices=DAMAGE_STATUS_CHOICES,
        default=DamageStatus.DAMAGED.value,
        help_text="Current status of the damage report",
    )

    notes = models.TextField(
        null=True, blank=True, help_text="Additional notes about the damage incident"
    )
    media_attachments = GenericRelation(Media)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Item Damage Report"
        verbose_name_plural = "Item Damage Reports"

    def __str__(self):
        return f"Damage Report - {self.item_instance.id} - {self.damage_source} - {self.status}"

    @property
    def batch_number(self):
        return (
            self.item_instance.batch.batch_number
            if self.item_instance and self.item_instance.batch
            else None
        )

    @property
    def item_name(self):
        return (
            self.item_instance.batch.item.name
            if self.item_instance and self.item_instance.batch
            else None
        )

    def get_media_attachments(self):
        content_type = ContentType.objects.get_for_model(self)
        return Media.objects.filter(content_type=content_type, object_id=self.id)

    def mark_damaged(self, user):
        self.status = DamageStatus.DAMAGED.value
        self.save_with_user(user=user)
