from django.db import models
from django.utils.timezone import now
from jobs.enums.subscription_status import SubscriptionStatus
from jobs.models import JobAddsOnRequest
from jobs.enums import (
    InvoiceStatus,
    INVOICE_STATUS_CHOICES,
    InvoiceType,
    INVOICE_TYPE_CHOICES,
    AddsOnStatus,
    JobStatus,
)
from django.core.exceptions import ValidationError
from users.models.timestamp import Timestamp
from django.utils.timezone import now, timedelta
from django.core.validators import MinValueValidator


class Invoice(Timestamp):
    job = models.ForeignKey(
        "Job", on_delete=models.CASCADE, related_name="invoices", null=True, blank=True
    )
    add_on_request = models.ForeignKey(
        JobAddsOnRequest,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="add_on_invoice",
    )
    inventory_request = models.ForeignKey(
        "inventories.InventoryRequest",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="inventory_invoice",
    )
    invoice_date = models.DateField(default=now)
    subscription = models.ForeignKey(
        "jobs.Subscription",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="subscription_invoice",
    )

    status = models.CharField(
        max_length=30,
        choices=INVOICE_STATUS_CHOICES,
        default=InvoiceStatus.PENDING.value,
    )
    service_price = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    tax_percentage = models.FloatField(
        default=15.0, validators=[MinValueValidator(0.0)]
    )
    total_amount = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    refund_amount = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    invoice_type = models.CharField(
        max_length=30, choices=INVOICE_TYPE_CHOICES, default=InvoiceType.SERVICE.value
    )
    payment_url = models.URLField(null=True, blank=True)
    expiry_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):

        return f"Invoice {self.id} for Job {self.job.id if self.job else self.subscription.id} (Add-on) - {self.invoice_type} - Status: {self.status}"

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
        expiry_time = self.expiry_at
        print("Expiry time", expiry_time)
        print("Current time", now())
        return now() > expiry_time

    def is_paid(self):
        self.status == InvoiceStatus.PAID.value
        return self.status == InvoiceStatus.PAID.value

    def is_valid_to_pay(self):
        return self.status in [InvoiceStatus.PENDING.value, InvoiceStatus.FAILED.value]

    def mark_as_paid(self):
        """Mark the invoice as paid and update status if not already paid or expire"""
        if self.status == InvoiceStatus.PAID.value:
            raise ValidationError("Invoice is already marked as paid.")

        self.status = InvoiceStatus.PAID.value
        self.save()

    def mark_as_failed(self):
        """Mark the invoice as paid and update status if not already paid or expired"""
        if self.status != InvoiceStatus.PENDING.value:
            raise ValidationError("Invoice is already marked as Paid/Failed.")
        self.status = InvoiceStatus.FAILED.value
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

    def save(self, *args, **kwargs):
        """Override save to handle expiry calculation"""
        if self.job == None and self.subscription == None:
            raise ValidationError("Job or Subscription is required")

        if not self.expiry_at:
            self.set_expiry()

        super().save(*args, **kwargs)

    def mark_expired(self):
        """Mark invoice as expired if it's past expiry time."""
        if self.is_expired() and self.status not in [
            InvoiceStatus.PAID.value,
            InvoiceStatus.CANCELLED.value,
        ]:
            self.status = InvoiceStatus.EXPIRED.value
            print(
                f"Expired Invoice id :{self.id} of type {self.invoice_type} of job {self.job.id if self.job else self.subscription.id}"
            )
            self.save()
            if (
                self.invoice_type == InvoiceType.ADDITIONAL_SERVICE.value
                or self.invoice_type == InvoiceType.ADDITIONAL_HOURS.value
            ):
                self.add_on_request.status = AddsOnStatus.FAILED.value
                self.add_on_request.save()

            elif self.invoice_type == InvoiceType.SERVICE.value:
                self.job.status = JobStatus.FAILED.value
                self.job.save()
            elif self.invoice_type == InvoiceType.INVENTORY.value:
                from jobs.utils import reject_inventory_invoice

                reject_inventory_invoice([self.id])

            else:
                self.subscription.status = SubscriptionStatus.FAILED.value
                self.subscription.save()
