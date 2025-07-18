from django.db import models
from django.utils.timezone import now
from jobs.models import JobAddsOnRequest
from jobs.enums import (
    InvoiceStatus,
    INVOICE_STATUS_CHOICES,
    InvoiceType,
    INVOICE_TYPE_CHOICES,
)
from django.core.exceptions import ValidationError
from users.models.timestamp import Timestamp
from django.utils.timezone import now, timedelta


class Invoice(Timestamp):
    job = models.ForeignKey("Job", on_delete=models.CASCADE, related_name="invoices")
    add_on_request = models.ForeignKey(
        JobAddsOnRequest,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="add_on_invoice",
    )
    invoice_date = models.DateField(default=now)
    total_amount = models.FloatField()  # Total amount for the add-on
    status = models.CharField(
        max_length=30,
        choices=INVOICE_STATUS_CHOICES,
        default=InvoiceStatus.PENDING.value,
    )
    invoice_type = models.CharField(
        max_length=30, choices=INVOICE_TYPE_CHOICES, default=InvoiceType.SERVICE.value
    )

    def __str__(self):
        return f"Invoice for Job {self.job.id} (Add-on) - {self.status}"

    def update_total_amount(self):
        """
        Update the total invoice amount based on the job's base price,
        additional services, and additional hours.
        """

        additional_services_total = (
            self.job.addon_services.aggregate(models.Sum("price"))["price__sum"] or 0
        )
        additional_hours_total = (
            self.job.addon_hours.aggregate(models.Sum("total_price"))["total__sum"] or 0
        )

        self.total_amount = (
            self.job.price + additional_services_total + additional_hours_total
        )
        self.save()

    def is_expired(self):
        expiry_minutes = 10 if self.add_on_request else 40
        expiry_time = self.created_at + timedelta(minutes=expiry_minutes)
        return now() > expiry_time

    def mark_as_paid(self):
        """Mark the invoice as paid and update status if not already paid or expired"""
        if self.status == InvoiceStatus.PAID.value:
            raise ValidationError("Invoice is already marked as paid.")

        if self.is_expired():
            raise ValidationError("Cannot pay for an expired invoice.")

        self.status = InvoiceStatus.PAID.value
        self.save()

    def set_expiry(self):
        """
        Set the expiry time based on whether the add-on request is present.
        If add_on_request is not null, expiry is 10 minutes; otherwise, it's 40 minutes.
        """
        if self.add_on_request:
            self.expiry_at = now() + timedelta(minutes=10)
        else:
            self.expiry_at = now() + timedelta(minutes=40)

        self.save()

    def save(self, *args, **kwargs):
        """Override save to handle expiry calculation"""

        if not self.expiry_at:
            self.set_expiry()

        super().save(*args, **kwargs)
