from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item_category import ItemCategory
from inventories.enums import MEASUREMENT_UNIT_CHOICES, ITEM_TYPE_CHOICES, ItemType
from django.core.validators import MinValueValidator
from inventories.validators import validate_image_format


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
    category = models.ForeignKey(
        ItemCategory,
        on_delete=models.SET_NULL,
        related_name="items",
        null=True,
        blank=True,
    )
    manufacturer = models.CharField(max_length=100, default=True, blank=True)
    purchase_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    selling_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    measurement_unit = models.CharField(
        max_length=100, choices=MEASUREMENT_UNIT_CHOICES, null=True, blank=True
    )
    is_consumable = models.BooleanField(default=False)
    barcode = models.CharField(max_length=255, unique=True)
    warranty = models.DateField()
    image = models.ImageField(
        upload_to="item_images/",
        null=True,
        blank=True,
        validators=[validate_image_format],
    )

    class Meta:
        ordering = ["-created_at"]
