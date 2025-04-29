from django.db import models
from django.forms import ValidationError
from users.models.timestamp import Timestamp
from users.models.vendor import Vendor

from inventories.enums import ORDER_STATUS_CHOICES
from django.core.validators import MinValueValidator
from django.db.models import Sum, F, ExpressionWrapper, FloatField, Case, When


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
    complete_purchase_order = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_number

    def clean(self, *args, **kwargs):
        if self.order_date >= self.expected_delivery_date:
            raise ValidationError(
                {
                    "order_date": "Order date must be greater than expected delivery date."
                }
            )

        super().clean(*args, **kwargs)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def update_total_amount(self):
        """
        Update the total amount based on the line items.
        It calculates as the sum of (received_quantity or ordered_quantity) * buying_price.
        If received_quantity is 0, ordered_quantity is used.
        """
        total = (
            self.line_items.aggregate(
                total_amount=Sum(
                    ExpressionWrapper(
                        Case(
                            When(receieved_quantity=0, then=F("ordered_quantity")),
                            default=F("receieved_quantity"),
                        )
                        * F("buying_price"),
                        output_field=FloatField(),
                    )
                )
            )["total_amount"]
            or 0.0
        )
        self.total_amount = total
        self.save()
