from datetime import date
from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from phonenumber_field.modelfields import PhoneNumberField
from django.contrib.contenttypes.fields import GenericRelation
from django.utils.timezone import now

from inventories.models.status_history_mixin import StatusHistoryMixin
from jobs.models import SegregationType, Media
from jobs.enums import MediaType

from users.models.timestamp import Timestamp
from users.enums import (
    ContractStatus,
    ContractPaymentTerms,
    ContractInstallmentStatus,
    CONTRACT_STATUS_CHOICES,
    CONTRACT_PAYMENT_TERMS_CHOICES,
    CONTRACT_INSTALLMENT_STATUS_CHOICES,
)


def today():
    return date.today()


class ContractClient(Timestamp):

    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)

    contact_number = PhoneNumberField(max_length=255, unique=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    company_name = models.CharField(max_length=255, null=True, blank=True)

    vat_number = models.CharField(max_length=50, null=True, blank=True)
    crn = models.CharField(max_length=50, null=True, blank=True)
    resident_id = models.CharField(max_length=50, null=True, blank=True)
    pin_code = models.CharField(max_length=50, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["email"],
                condition=~Q(email__in=[None, ""]),
                name="unique_contract_client_email",
            ),
            models.UniqueConstraint(
                fields=["vat_number"],
                condition=~Q(vat_number__in=[None, ""]),
                name="unique_contract_client_vat_number",
            ),
            models.UniqueConstraint(
                fields=["crn"],
                condition=~Q(crn__in=[None, ""]),
                name="unique_contract_client_crn",
            ),
            models.UniqueConstraint(
                fields=["resident_id"],
                condition=~Q(resident_id__in=[None, ""]),
                name="unique_contract_client_resident_id",
            ),
            models.UniqueConstraint(
                fields=["pin_code"],
                condition=~Q(pin_code__in=[None, ""]),
                name="unique_contract_client_pin_code",
            ),
        ]

    def __str__(self):
        return f"ID: {self.id} - {self.contact_number} - {self.first_name} {self.last_name}"


class Contract(Timestamp):
    contract_client = models.ForeignKey(
        "ContractClient", on_delete=models.CASCADE, related_name="contracts"
    )

    start_date = models.DateField(validators=[MinValueValidator(limit_value=today)])
    end_date = models.DateField()
    duration = models.IntegerField(default=0, validators=[MinValueValidator(0)])

    service_days = models.JSONField(default=list)

    status = models.CharField(
        max_length=50,
        choices=CONTRACT_STATUS_CHOICES,
        default=ContractStatus.ACTIVE.value,
    )

    payment_term = models.CharField(
        max_length=50,
        choices=CONTRACT_PAYMENT_TERMS_CHOICES,
        default=ContractPaymentTerms.UPFRONT_ONE_TIME_PAYMENT.value,
    )
    payment_start_date = models.DateField()
    amount = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])

    contract_proposal = GenericRelation(
        Media,
        related_query_name="contract_proposals",
        limit_choices_to={"media_type": MediaType.CONTRACT_PROPOSAL},
    )
    service_proposal = GenericRelation(
        Media,
        related_query_name="service_proposals",
        limit_choices_to={"media_type": MediaType.SERVICE_PROPOSAL},
    )

    def clean(self):
        super().clean()

        if self.start_date and self.end_date and (self.start_date > self.end_date):
            raise ValidationError("The contract end date must be after the start date.")

        if self.payment_start_date and self.start_date:
            if self.payment_start_date < self.start_date:
                raise ValidationError(
                    "The payment start date cannot be earlier than the contract start date."
                )
            if (
                self.payment_start_date.month != self.start_date.month
                or self.payment_start_date.year != self.start_date.year
            ):
                raise ValidationError(
                    "The payment start date must be within the same month and year as the contract start date."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        if self.start_date and self.end_date:
            from dateutil.relativedelta import relativedelta

            delta = relativedelta(self.end_date, self.start_date)
            self.duration = delta.years * 12 + delta.months
            if delta.days > 0:
                self.duration += 1

        return super().save(*args, **kwargs)

    def __str__(self):
        client_name = (
            f"{self.contract_client.first_name} {self.contract_client.last_name}"
        )
        return f"ID: {self.id} - Status: {self.status} - Client: {self.contract_client.id} {client_name}"


class ContractServices(Timestamp):
    contract = models.ForeignKey(
        Contract, on_delete=models.CASCADE, related_name="services"
    )
    segregation_type = models.ForeignKey(
        SegregationType,
        on_delete=models.CASCADE,
        related_name="contract_services",
    )

    start_date = models.DateField(validators=[MinValueValidator(limit_value=today)])
    end_date = models.DateField()

    no_of_hours = models.IntegerField(validators=[MinValueValidator(1)])
    no_of_employees = models.IntegerField(validators=[MinValueValidator(1)])
    price = models.FloatField(validators=[MinValueValidator(0.0)])

    def clean(self):
        super().clean()

        if self.start_date and self.end_date and (self.start_date > self.end_date):
            raise ValidationError(
                "The service end date must be after the service start date."
            )

        if self.contract:
            if (
                self.start_date
                and self.contract.start_date
                and self.start_date < self.contract.start_date
            ):
                raise ValidationError(
                    "The service start date cannot be earlier than the contract start date."
                )

            if (
                self.end_date
                and self.contract.end_date
                and self.end_date > self.contract.end_date
            ):
                raise ValidationError(
                    "The service end date cannot be later than the contract end date."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"ID: {self.id} - Contract: {self.contract.id} - Service: {self.segregation_type.id} {self.segregation_type.name}"


class ContractInstallment(Timestamp, StatusHistoryMixin):
    contract = models.ForeignKey(
        "Contract", on_delete=models.CASCADE, related_name="installments"
    )

    start_date = models.DateField(validators=[MinValueValidator(limit_value=today)])
    due_date = models.DateField()

    amount = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])

    status = models.CharField(
        max_length=50,
        choices=CONTRACT_INSTALLMENT_STATUS_CHOICES,
        default=ContractInstallmentStatus.INITIAL.value,
    )

    def __str__(self):
        return f"ID: {self.id} - Status: {self.status} - Contract: {self.contract.id}"
