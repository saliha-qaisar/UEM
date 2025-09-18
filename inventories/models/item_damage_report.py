from django.db import models
from users.models.timestamp import Timestamp
from users.models.coordinator import Coordinator
from inventories.models.batch import Batch
from inventories.models.status_history_mixin import StatusHistoryMixin
from inventories.enums import DamageSource, DAMAGE_SOURCE_CHOICES, DamageStatus
from jobs.models.media import Media
from django.contrib.contenttypes.models import ContentType

class ItemDamageReport(StatusHistoryMixin, Timestamp):
    """
    Model representing a damage report for inventory items.
    Uses StatusHistoryMixin for automatic status tracking and Media model for attachments.
    """
    
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name="damage_reports",
        help_text="The batch where damage occurred"
    )
    
    damage_source = models.CharField(
        max_length=50,
        choices=DAMAGE_SOURCE_CHOICES,
        help_text="Source/reason for the damage"
    )
    
    reported_by = models.ForeignKey(
        Coordinator,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_damages",
        help_text="Coordinator who reported the damage"
    )
    
    resolved_by = models.ForeignKey(
        Coordinator,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_damages",
        help_text="Coordinator who resolved the damage"
    )
    
    notes = models.TextField(
        null=True,
        blank=True,
        help_text="Additional notes about the damage incident"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.pk and not self.status:
            self.status = DamageStatus.DAMAGED.value

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Item Damage Report"
        verbose_name_plural = "Item Damage Reports"

    def __str__(self):
        return f"Damage Report - {self.batch.batch_number} - {self.damage_source} - {self.status}"

    @property
    def batch_number(self):
        """Get batch number from related batch."""
        return self.batch.batch_number if self.batch else None
        
    @property
    def item_name(self):
        """Get item name from related batch."""
        return self.batch.item.name if self.batch and self.batch.item else None
        
    @property
    def is_resolved(self):
        """Check if damage is resolved."""
        return self.status == DamageStatus.RESOLVED.value
        
    def get_media_attachments(self):

        content_type = ContentType.objects.get_for_model(self)
        return Media.objects.filter(
            content_type=content_type,
            object_id=self.id
        )
        
    def get_status_history(self):
        """Get all status changes for this damage report."""
        return self.status_history.all().order_by('-created_at')
        
    def mark_resolved(self, user):
        """Mark damage as resolved with proper history tracking."""
        self.status = DamageStatus.RESOLVED.value
        self.resolved_by = user.coordinator if hasattr(user, 'coordinator') else None
        self.save_with_user(user=user)
        
    def mark_damaged(self, user):
        """Mark as damaged with proper history tracking."""
        self.status = DamageStatus.DAMAGED.value
        self.save_with_user(user=user)
