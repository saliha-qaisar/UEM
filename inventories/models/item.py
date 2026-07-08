from django.db import models
from users.models.timestamp import Timestamp
from users.models.skill import Skill
from inventories.models.item_category import ItemCategory
from inventories.enums import MEASUREMENT_UNIT_CHOICES, ITEM_TYPE_CHOICES, ItemType
from django.core.validators import MinValueValidator
from inventories.validators import validate_image_format


class Item(Timestamp):
    """
    Model representing a item.
    """

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)
    type = models.CharField(
        max_length=100, choices=ITEM_TYPE_CHOICES, default=ItemType.STOCK.value
    )
    category = models.ForeignKey(
        ItemCategory,
        on_delete=models.CASCADE,
        related_name="items",
    )
    manufacturer = models.CharField(max_length=100, null=True, blank=True)
    measurement_unit = models.CharField(
        max_length=100, choices=MEASUREMENT_UNIT_CHOICES, null=True, blank=True
    )
    minimum_markup = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    is_consumable = models.BooleanField(default=False)
    barcode = models.CharField(max_length=50, unique=True, blank=True)
    image = models.CharField(max_length=1000, blank=True, null=True)
    skill_set = models.ManyToManyField(Skill, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        """
        Saves the item instance.

        If the item does not have a barcode, automatically generates one as a
        zero-padded number. The number is determined by the id of the last item
        saved, or 0 if no items have been saved yet. The number is then zero-padded
        to at least 6 characters.
        """
        if not self.barcode:
            last_item = Item.objects.order_by("-id").first()
            last_number = (
                int(last_item.barcode)
                if last_item and last_item.barcode.isdigit()
                else 0
            )

            new_number = last_number + 1
            self.barcode = str(new_number).zfill(6)

        # print(f"Item skills {self.skill_set.all()} saved with barcode {self.barcode}")
        super().save(*args, **kwargs)

    def get_quantity(self):
        """
        Returns the total quantity available across all batches for this item.
        """
        return sum(batch.quantity for batch in self.batches.all())

    def get_available_quantity(self):
        """
        Returns the total quantity available across all batches for this item.
        """
        return sum(
            batch.instances.filter(status="Unassigned").count()
            for batch in self.batches.all()
        )

    def get_price(self):
        """
        Returns the total quantity available across all batches for this item.
        """
        purchase_price = self.batches.first().purchase_price
        markup = self.batches.first().markup
        sale_price = purchase_price * (markup / 100) + purchase_price
        return round(sale_price, 2) if sale_price else 0.0
