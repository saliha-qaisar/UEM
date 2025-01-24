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
    serial_numbers = ArrayField(
        models.CharField(max_length=100), blank=True, default=list
    )

    class Meta:
        ordering = ["-created_at"]

    def clean(self):

        if self.quantity != len(self.serial_numbers):
            raise ValidationError(
                "The number of serial numbers must match the quantity.",
            )

        if len(self.serial_numbers) != len(set(self.serial_numbers)):
            raise ValidationError("Serial numbers must be unique.")

        super().clean()

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
