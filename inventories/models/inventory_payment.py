from django.core.validators import MinValueValidator
from django.db import models

from inventories.enums import PAYMENT_MODE_CHOICES, PAYMENT_STATUS_CHOICES
from inventories.models import InventoryInvoice
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models.timestamp import Timestamp


class InventoryPayment(Timestamp, StatusHistoryMixin):
    """
    Model representing a inventory payment.
    """

    inventory_invoice = models.ForeignKey(
        InventoryInvoice, on_delete=models.CASCADE, related_name="payments"
    )
    date = models.DateField()
    amount = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    mode = models.CharField(max_length=100, choices=PAYMENT_MODE_CHOICES)
    status = models.CharField(max_length=100, choices=PAYMENT_STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]
