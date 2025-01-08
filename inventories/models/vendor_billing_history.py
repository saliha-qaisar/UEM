from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import Vendor, InventoryInvoice
from inventories.enums import ACTION_TYPE_CHOICES


class VendorBillingHistory(Timestamp):
    """
    Model representing a vendor billing history.
    """

    vendor = models.ForeignKey(
        Vendor, on_delete=models.SET_NULL, null=True, related_name='billing_history'
    )
    inventory_invoice = models.ForeignKey(
        InventoryInvoice,
        on_delete=models.SET_NULL,
        null=True,
        related_name='billing_history',
    )
    action_date = models.DateField()
    action_type = models.CharField(max_length=100, choices=ACTION_TYPE_CHOICES)

    class Meta:
        ordering = ["-created_at"]
