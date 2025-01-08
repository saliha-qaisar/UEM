from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import PurchaseOrder
from django.core.validators import MinValueValidator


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
