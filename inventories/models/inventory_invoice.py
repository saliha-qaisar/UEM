from django.core.validators import MinValueValidator
from django.db import models

from inventories.enums import PAYMENT_STATUS_CHOICES, PaymentStatus
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models.timestamp import Timestamp


class InventoryInvoice(Timestamp, StatusHistoryMixin):
    """
    Model representing a inventory invoice.
    """

    purchase_order = models.ForeignKey(
        "PurchaseOrder",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="inventory_invoices",
    )
    invoice_date = models.DateField()
    amount_due = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    status = models.CharField(
        max_length=100,
        choices=PAYMENT_STATUS_CHOICES,
        default=PaymentStatus.PENDING.value,
    )
    inventory_request = models.ForeignKey(
        "InventoryRequest",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="inventory_invoices",
    )

    def clean(self):
        if self.purchase_order == None and self.inventory_request == None:
            raise ValueError("Either purchase order or inventory request is required")
        return super().clean()

    class Meta:
        ordering = ["-created_at"]
