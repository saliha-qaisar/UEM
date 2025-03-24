from django.db import models
from users.models.timestamp import Timestamp
from users.models.vendor import Vendor

from inventories.enums import ORDER_STATUS_CHOICES
from django.core.validators import MinValueValidator
from django.db.models import Sum, F, ExpressionWrapper, FloatField
import uuid


class PurchaseOrder(Timestamp):
    """
    Model representing a purchase order.
    """

    vendor = models.ForeignKey(
        Vendor, on_delete=models.SET_NULL, null=True, related_name="purchase_orders"
    )
    # TODO: I removed this relation becuase there is no UI for it
    # procurement = models.ForeignKey(
    #     "Procurement",
    #     on_delete=models.SET_NULL,
    #     null=True,
    #     related_name="purchase_orders",
    # )

    order_number = models.CharField(max_length=100, unique=True)
    order_date = models.DateField(null=True)
    expected_delivery_date = models.DateField(null=True)
    total_amount = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    additional_notes = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=100, choices=ORDER_STATUS_CHOICES, default="Pending"
    )

    class Meta:
        ordering = ["-created_at"]

    def update_total_amount(self):
        """
        Update the total amount based on the line items.
        It calculates as the sum of (ordered_quantity * buying_price).
        """
        total = (
            self.line_items.aggregate(
                total_amount=Sum(
                    ExpressionWrapper(
                        F("ordered_quantity") * F("buying_price"),
                        output_field=FloatField(),
                    )
                )
            )["total_amount"]
            or 0.0
        )
        self.total_amount = total
        self.save()
