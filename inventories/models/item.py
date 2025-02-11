from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item_subcategory import ItemSubcategory
from inventories.models.inventory import Inventory
from inventories.enums import MEASUREMENT_UNIT_CHOICES, ITEM_TYPE_CHOICES, ItemType
from django.core.validators import MinValueValidator


class Item(Timestamp):
    """
    Model representing a item.
    """

    name = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)
    type = models.CharField(
        max_length=100, choices=ITEM_TYPE_CHOICES, default=ItemType.STOCK.value
    )
    quantity = models.IntegerField(default=0, validators=[MinValueValidator(0.0)])
    sub_category = models.ForeignKey(
        ItemSubcategory, on_delete=models.CASCADE, related_name="items"
    )
    manufacturer = models.CharField(max_length=100, default=True, blank=True)
    purchase_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    selling_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    inventory = models.ForeignKey(
        Inventory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
    )
    measurement_unit = models.CharField(
        max_length=100, choices=MEASUREMENT_UNIT_CHOICES, default=True, blank=True
    )
    is_consumable = models.BooleanField(default=False)
    barcode = models.CharField(max_length=255)

    class Meta:
        ordering = ["-created_at"]
