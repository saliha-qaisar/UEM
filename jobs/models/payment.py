from django.db import models
from django.utils.timezone import now
from jobs.models import Invoice
from jobs.enums import PaymentStatus, PAYMENT_STATUS_CHOICES
from users.models.timestamp import Timestamp


class Payment(Timestamp):
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="payments"
    )
    amount = models.FloatField()

    status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default=PaymentStatus.INITIATED
    )

    gateway_name = models.CharField(max_length=100, blank=True, null=True)
    charge_id = models.CharField(max_length=255, blank=True, null=True)
    gateway_response = models.JSONField(blank=True, null=True)

    card_last4 = models.CharField(max_length=4, blank=True, null=True)
    card_brand = models.CharField(max_length=50, blank=True, null=True)

    paid_at = models.DateTimeField(default=now)

    def __str__(self):
        return f"Payment of {self.amount} for Invoice {self.invoice.id} [{self.status}]"
