from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import PurchaseOrder
from django.core.validators import MinValueValidator
from rest_framework.exceptions import ValidationError


class OrderLineItem(Timestamp):
    """
    Model representing an order line item.
    """

    item = models.ForeignKey(
        "Item", on_delete=models.CASCADE, related_name="line_items"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.SET_NULL, null=True, related_name="line_items"
    )
    ordered_quantity = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    receieved_quantity = models.IntegerField(
        default=0, validators=[MinValueValidator(0)]
    )
    buying_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    markup = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    barcode = models.CharField(max_length=50, null=True, blank=True)
    warranty = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def line_total(self):
        """
        Calculate the total cost of this line item.
        """
        return self.ordered_quantity * self.buying_price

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
        self.full_clean()
        super().save(*args, **kwargs)

        if self.purchase_order:
            self.purchase_order.update_total_amount()
