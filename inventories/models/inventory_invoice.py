from django.db import models
from users.models.timestamp import Timestamp
from inventories.enums import PAYMENT_STATUS_CHOICES
from django.core.validators import MinValueValidator
from inventories.models.status_history_mixin import StatusHistoryMixin


class InventoryInvoice(Timestamp, StatusHistoryMixin):
    """
    Model representing a inventory invoice.
    """

    purchase_order = models.ForeignKey(
        "PurchaseOrder", on_delete=models.CASCADE, null=True, blank=True
    )
    invoice_date = models.DateField()
    amount_due = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    status = models.CharField(
        max_length=100, choices=PAYMENT_STATUS_CHOICES, default="Pending"
    )
    inventory_request = models.ForeignKey(
        "InventoryRequest", on_delete=models.CASCADE, null=True, blank=True
    )

    def clean(self):
        if self.purchase_order == None and self.inventory_request == None:
            raise ValueError("Either purchase order or inventory request is required")
        return super().clean()

    class Meta:
        ordering = ["-created_at"]
