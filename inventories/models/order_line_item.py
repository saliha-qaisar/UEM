from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import PurchaseOrder
from django.core.validators import MinValueValidator
from django.contrib.postgres.fields import ArrayField
from rest_framework.exceptions import ValidationError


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
    serial_numbers = ArrayField(models.CharField(max_length=100), default=list)
    warranty = ArrayField(models.DateField(), default=list)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        """
        Validates that the quantity matches the number of serial numbers and that all serial numbers are unique.

        Raises:
            ValidationError: If the quantity does not match the number of serial numbers, or if the serial numbers are not unique.
        """
        if self.quantity != len(self.serial_numbers):
            raise ValidationError(
                "The number of serial numbers must match the quantity.",
            )

        if len(self.serial_numbers) != len(set(self.serial_numbers)):
            raise ValidationError("Serial numbers must be unique.")

        if self.quantity != len(self.warranty):
            raise ValidationError(
                "The number of warranties must match the quantity.",
            )
        super().clean()

    def save(self, *args, **kwargs):

        if self.item:
            purchase_price = self.item.purchase_price
            self.line_total = purchase_price * self.quantity

        self.full_clean()
        super().save(*args, **kwargs)

        if self.purchase_order:
            self.purchase_order.update_total_amount()
