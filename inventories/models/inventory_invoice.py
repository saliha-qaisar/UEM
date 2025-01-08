from django.db import models
from users.models.timestamp import Timestamp
from inventories.enums import PAYMENT_STATUS_CHOICES
from django.core.validators import MinValueValidator


class InventoryInvoice(Timestamp):
    """
    Model representing a inventory invoice.
    """

    purchase_order = models.ForeignKey('PurchaseOrder', on_delete=models.CASCADE)
    billing_cycle = models.ForeignKey(
        'BillingCycle', on_delete=models.SET_NULL, null=True
    )
    invoice_date = models.DateField()
    amount_due = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    payment_status = models.CharField(max_length=100, choices=PAYMENT_STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]
