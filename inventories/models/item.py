from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.inventory import Inventory
from inventories.enums import MEASUREMENT_UNIT_CHOICES, ITEM_TYPE_CHOICES


class Item(Timestamp):
    """
    Model representing a item.
    """

    name = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)
    type = models.CharField(max_length=100, choices=ITEM_TYPE_CHOICES)
    quantity = models.IntegerField(default=0)
    manufacturer = models.CharField(max_length=100, choices=MEASUREMENT_UNIT_CHOICES)
    cost_price = models.FloatField(default=0)
    selling_price = models.FloatField(default=0)
    inventory = models.ForeignKey(
        Inventory, on_delete=models.CASCADE, related_name="items"
    )
    measurement_unit = models.CharField(max_length=100)
    is_consumable = models.BooleanField(default=False)
    barcode = models.CharField(max_length=255)

    class Meta:
        ordering = ["-created_at"]
