from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item import Item
from inventories.models.inventory import Inventory
from django.core.validators import MinValueValidator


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
    selling_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])

    class Meta:
        ordering = ["-created_at"]
