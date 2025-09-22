from django.db import models
from django.core.validators import MinValueValidator
from django.forms import ValidationError
from jobs.enums import (
    ADDS_ON_TYPE,
    AddsOnType,
    AddsOnStatus,
    ADDS_ON_STATUS_CHOICES,
    JobType,
    RefundPaymentStatus,
    REFUND_PAYMENT_STATUS_CHOICES,
)
from users.models.timestamp import Timestamp
from jobs.models import SegregationType


class JobAddsOnRequest(
    Timestamp,
):
    job = models.ForeignKey(
        "Job", on_delete=models.CASCADE, related_name="add_on_services"
    )
    adds_on_type = models.CharField(
        max_length=30, choices=ADDS_ON_TYPE, default=AddsOnType.SERVICES.value
    )
    rate_per_hour = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    total_price = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    status = models.CharField(
        max_length=30,
        choices=ADDS_ON_STATUS_CHOICES,
        default=AddsOnStatus.PENDING_PAYMENT.value,
    )
    refund_status = models.CharField(
        max_length=40,
        choices=REFUND_PAYMENT_STATUS_CHOICES,
        default=RefundPaymentStatus.NOT_REQUESTED.value,
    )
    segregation_type = models.ForeignKey(
        SegregationType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="add_on_services",
    )
    no_of_hours = models.IntegerField(
        null=True, blank=True, validators=[MinValueValidator(0)], default=0
    )
    no_of_employees = models.IntegerField(
        null=True, blank=True, validators=[MinValueValidator(0)], default=0
    )
    requested_by = models.ForeignKey(
        "users.Employee", on_delete=models.SET_NULL, null=True, blank=True
    )

    def clean(self):
        super().clean()

        if self.adds_on_type == AddsOnType.HOURS.value:
            if self.no_of_hours is None or self.no_of_hours <= 0:
                raise ValidationError(
                    {
                        "no_of_hours": "Number of hours is required when add-on type is HOURS"
                    }
                )
            if not self.rate_per_hour or self.rate_per_hour <= 0:
                raise ValidationError(
                    {
                        "rate_per_hour": "Rate per hour must be positive when add-on type is HOURS"
                    }
                )

        elif self.adds_on_type == AddsOnType.SERVICES.value:
            if not self.segregation_type:
                raise ValidationError(
                    {
                        "segregation_type": "Segregation type is required when add-on type is SERVICES"
                    }
                )

            if self.segregation_type:
                if self.segregation_type.job_type == JobType.HOURLY.value:
                    if not self.no_of_hours or self.no_of_hours <= 0:
                        raise ValidationError(
                            {
                                "no_of_hours": "Number of hours is required for hourly segregation type"
                            }
                        )
                    if not self.no_of_employees or self.no_of_employees <= 0:
                        raise ValidationError(
                            {
                                "no_of_employees": "Number of employees is required for hourly segregation type"
                            }
                        )

                elif self.segregation_type.job_type == JobType.FIXED.value:
                    self.no_of_hours = 0
                    self.no_of_employees = 0

    def save(self, *args, **kwargs):

        super().full_clean()
        if self.adds_on_type == AddsOnType.HOURS.value:
            self.total_price = self.no_of_hours * self.rate_per_hour
        # elif self.segregation_type.job_type == JobType.HOURLY.value:
        #     self.rate_per_hour = self.segregation_type.price_per_unit.first().price

        #     self.total_price = (
        #         self.no_of_employees * self.rate_per_hour*self.no_of_hours
        #     )
        # else:
        #     self.total_price =  self.segregation_type.no_of_employees * self.rate_per_hour * self.no_of_hours

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Add-on Request of Type {self.adds_on_type }  (Job: {self.job.id})  - Status: {self.status} "
