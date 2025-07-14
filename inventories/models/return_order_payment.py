from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from inventories.enums import PAYMENT_MODE_CHOICES, PAYMENT_STATUS_CHOICES
from inventories.models.return_order_invoice import ReturnOrderInvoice
from users.models.timestamp import Timestamp


class ReturnOrderPayment(Timestamp):
    """
    Model representing a return order payment.
    """

    return_order_inovice = models.ForeignKey(
        ReturnOrderInvoice,
        on_delete=models.CASCADE,
        related_name="return_order_payment",
    )
    date = models.DateField()
    amount = models.FloatField(validators=[MinValueValidator(0)])
    payment_mode = models.CharField(max_length=100, choices=PAYMENT_MODE_CHOICES)
    payment_status = models.CharField(max_length=100, choices=PAYMENT_STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):

        if (
            self.return_order_invoice
            and self.amount > self.return_order_invoice.amount_due
        ):
            raise ValidationError(
                {"amount": "Payment amount cannot exceed the invoice's due amount."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
