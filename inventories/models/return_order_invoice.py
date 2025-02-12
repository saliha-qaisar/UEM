from django.db import models
from django.core.validators import MinValueValidator
from users.models.timestamp import Timestamp
from inventories.enums import PAYMENT_STATUS_CHOICES
from inventories.models.return_order import ReturnOrder


class ReturnOrderInvoice(Timestamp):
    """
    Model representing a return order invoice.
    """

    return_order = models.ForeignKey(
        ReturnOrder, on_delete=models.CASCADE, related_name='return_order_invoice'
    )
    date = models.DateField()
    amount_due = models.FloatField(validators=[MinValueValidator(0)])
    payment_status = models.CharField(max_length=100, choices=PAYMENT_STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]
