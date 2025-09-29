from django.db import models
from django.core.validators import MinValueValidator
from phonenumber_field.modelfields import PhoneNumberField

from users.models.timestamp import Timestamp
from inventories.models.status_history_mixin import StatusHistoryMixin
from jobs.models import SegregationType, Media
from users.enums import (
    PAYMENT_STATUS_CHOICES,
    PAYMENT_TERMS_CHOICES,
    PaymentStatus,
)
from django.contrib.contenttypes.fields import GenericRelation


class ContractClient(Timestamp):
    email = models.EmailField(max_length=255, blank=True, null=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150, blank=True, null=True)
    phone_number = PhoneNumberField(max_length=250, unique=True)
    company_name = models.CharField(max_length=255, unique=True)
    vat_number = models.CharField(max_length=50)
    crn = models.CharField(max_length=50, unique=True)
    resident_id = models.CharField(max_length=50)
    pin_code = models.CharField(max_length=20)
    address = models.TextField(null=True, blank=True)


class Contract(models.Model):
    contract_client = models.ForeignKey(
        "ContractClient", on_delete=models.CASCADE, related_name="contracts"
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)

    contract_duration = models.CharField(max_length=20, blank=True)
    service_days = models.JSONField(default=list)

    def save(self, *args, **kwargs):
        if self.start_date and self.end_date:
            delta = self.end_date - self.start_date
            self.contract_duration = f"{delta.days} days"
        else:
            self.contract_duration = ""
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Contract {self.pk} for {self.contract_client}"


class ContractServices(models.Model):
    """
    Contract-specific categorization of services.
    """
    contract = models.ForeignKey(
        Contract, on_delete=models.CASCADE, related_name="categories"
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)

    segregation_type = models.ForeignKey(
        SegregationType,
        on_delete=models.CASCADE,
        related_name="contract_categories",
    )
    no_of_hours = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    no_of_employees = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    estimated_time = models.DurationField()
    price = models.FloatField(validators=[MinValueValidator(0.0)])

    def __str__(self):
        return f"{self.segregation_type.name} for {self.contract}"



class ContractPayment(Timestamp):
    contract = models.ForeignKey(
        "Contract", on_delete=models.CASCADE, related_name="payments"
    )
    start_date = models.DateField()
    due_date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=50,
        choices=PAYMENT_STATUS_CHOICES,
        default=PaymentStatus.INITIAL.value,
    )
    media_attachments = GenericRelation(Media)

    def __str__(self):
        return f"Payment ({self.status}) for {self.contract}"
