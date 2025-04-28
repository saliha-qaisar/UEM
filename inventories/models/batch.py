from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item import Item
from inventories.models.inventory import Inventory
from django.core.validators import MinValueValidator
from rest_framework.exceptions import ValidationError


class Batch(Timestamp):
    """
    Model representing a batch.
    """

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="batches")
    batch_number = models.CharField(max_length=50, unique=True)
    warranty = models.DateField()
    inventory = models.ForeignKey(
        Inventory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
    )
    quantity = models.IntegerField(default=0, validators=[MinValueValidator(0.0)])
    purchase_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    markup = models.FloatField(default=0, validators=[MinValueValidator(0.0)])

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        """
        Ensures that the markup is at least the minimum markup specified in the associated Item.
        """
        super().clean()

        if self.item and self.markup < self.item.minimum_markup:
            raise ValidationError(
                {
                    "markup": f"Markup ({self.markup}) cannot be less than the minimum markup ({self.item.minimum_markup}) set for this item."
                }
            )

    def save(self, *args, **kwargs):
        """
        Calls clean() before saving to enforce validation.
        """
        self.full_clean()
        super().save(*args, **kwargs)

    def get_available_quantity(self):
        """
        Returns the total quantity available across  batches for this item.
        """
        from inventories.models.item_instance import ItemInstance

        return ItemInstance.objects.filter(batch=self, status="Unassigned").count()
