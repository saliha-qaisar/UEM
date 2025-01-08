from django.db import models
from users.models.timestamp import Timestamp
from inventories.enums import ORDER_STATUS_CHOICES
from django.core.validators import MinValueValidator


class PurchaseOrder(Timestamp):
    """
    Model representing a purchase order.
    """

    vendor = models.ForeignKey(
        'Vendor', on_delete=models.SET_NULL, null=True, related_name="purchase_orders"
    )
    procurement = models.ForeignKey(
        'Procurement',
        on_delete=models.SET_NULL,
        null=True,
        related_name='purchase_orders',
    )
    order_date = models.DateField()
    status = models.CharField(max_length=100, choices=ORDER_STATUS_CHOICES)
    total_amount = models.FloatField(validators=[MinValueValidator(0.0)])

    class Meta:
        ordering = ["-created_at"]
