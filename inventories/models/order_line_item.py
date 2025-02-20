from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import PurchaseOrder
from django.core.validators import MinValueValidator
from django.contrib.postgres.fields import ArrayField
from rest_framework.exceptions import ValidationError


class OrderLineItem(Timestamp):
    """
    Model representing a order line item.
    """

    item = models.ForeignKey(
        'Item', on_delete=models.CASCADE, related_name='line_items'
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.SET_NULL, null=True, related_name='line_items'
    )
    quantity = models.IntegerField(validators=[MinValueValidator(0)])
    line_total = models.FloatField(validators=[MinValueValidator(0.0)])

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):

        if self.item:
            purchase_price = self.item.purchase_price
            self.line_total = purchase_price * self.quantity

        self.full_clean()
        super().save(*args, **kwargs)

        if self.purchase_order:
            self.purchase_order.update_total_amount()
