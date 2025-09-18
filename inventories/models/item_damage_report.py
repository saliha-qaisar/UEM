from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from users.models.coordinator import Coordinator
from inventories.models.item_instance import ItemInstance
from inventories.models.batch import Batch
from inventories.enums import DamageSource, DAMAGE_SOURCE_CHOICES


class ItemDamageReport(models.Model):
    """
    Model representing a damage report for inventory items.
    Tracks when items are marked as damaged, by whom, and with supporting evidence.
    """

    item_instance = models.ForeignKey(
        ItemInstance,
        on_delete=models.CASCADE,
        related_name="damage_reports",
        help_text="The specific item instance that was damaged"
    )
    
    marked_damaged = models.DateTimeField(
        auto_now_add=True,
        help_text="Timestamp when the item was marked as damaged"
    )
    
    unmarked_damaged = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the item was unmarked as damaged"
    )
    
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name="damage_reports",
        help_text="The batch this damaged item belongs to"
    )
    
    reported_by = models.ForeignKey(
        Coordinator,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="damage_reports",
        help_text="Coordinator who marked the item as damaged"
    )
    
    damage_source = models.CharField(
        max_length=50,
        choices=DAMAGE_SOURCE_CHOICES,
        help_text="Source/reason for the damage"
    )
    
    batch_number = models.CharField(
        max_length=50,
    )
    
    media_url_1 = models.URLField(
        max_length=1000,
        null=True,
        blank=True,
    )
    
    media_url_2 = models.URLField(
        max_length=1000,
        null=True,
        blank=True,
    )
    
    media_url_3 = models.URLField(
        max_length=1000,
        null=True,
        blank=True,
    )
    
    
    notes = models.TextField(
        null=True,
        blank=True,
        help_text="Additional notes about the damage incident"
    )

    class Meta:
        ordering = ["-marked_damaged"]
        verbose_name = "Item Damage Report"
        verbose_name_plural = "Item Damage Reports"

    def __str__(self):
        return f"Damage Report - {self.batch_number} - {self.damage_source} - {self.marked_damaged.strftime('%Y-%m-%d')}"

    def save(self, *args, **kwargs):
        """
        Override save to populate batch_number from the related batch.
        """
        if self.batch:
            self.batch_number = self.batch.batch_number
        super().save(*args, **kwargs)

    def get_media_urls(self):
        """
        Returns a list of non-empty media URLs.
        """
        urls = []
        for url in [self.media_url_1, self.media_url_2, self.media_url_3]:
            if url:
                urls.append(url)
        return urls

    def get_item_details(self):
        """
        Returns basic item information for quick reference.
        """
        if self.item_instance and self.item_instance.batch and self.item_instance.batch.item:
            item = self.item_instance.batch.item
            return {
                "item_id": item.id,
                "item_name": item.name,
                "item_barcode": item.barcode,
                "serial_number": str(self.item_instance.serial_number),
            }
        return None
