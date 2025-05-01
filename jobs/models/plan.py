from django.db import models
from django.core.validators import MinValueValidator
from rest_framework.exceptions import ValidationError

from users.models.timestamp import Timestamp
from jobs.models import Package
from jobs.enums import (
    SUBSCRIPTION_PLAN_TYPE_CHOICES,
    SubscriptionPlanType,
    SUBSCRIPTION_PAYMENT_METHOD_CHOICES,
    SubscriptionPaymentMethod,
    RecurrencePattern,
    RECURRENCE_PATTERN_CHOICES,
)


class Plan(Timestamp):
    """
    Model to represent a plan offered by subscription.

    """

    name = models.CharField(max_length=100)
    package = models.ForeignKey(
        Package, on_delete=models.CASCADE, related_name="plan", null=True
    )
    type = models.CharField(
        max_length=100,
        choices=SUBSCRIPTION_PLAN_TYPE_CHOICES,
        default=SubscriptionPlanType.FIXED.value,
    )
    payment_method = models.CharField(
        max_length=100,
        choices=SUBSCRIPTION_PAYMENT_METHOD_CHOICES,
        default=SubscriptionPaymentMethod.PRE_PAID.value,
    )
    validity = models.IntegerField(
        default=0, validators=[MinValueValidator(0)], null=True, blank=True
    )
    price = models.FloatField(
        default=0.0, validators=[MinValueValidator(0.0)], null=True, blank=True
    )
    discount = models.ForeignKey(
        "Discount", on_delete=models.SET_NULL, null=True, blank=True
    )
    recurrence_pattern = models.CharField(
        max_length=100,
        choices=RECURRENCE_PATTERN_CHOICES,
        default=RecurrencePattern.Monthly.value,
    )

    def __str__(self):
        return self.name

    def clean(self):
        if self.type == "Fixed" and self.validity == 0:
            raise ValidationError("Fixed Plan must have a validity period.")
        if self.type == "Fixed" and self.price == 0.0:
            raise ValidationError("Fixed Plan must have a price.")
        if self.type == "On-Demand" and not self.discount:
            raise ValidationError("On-Demand Plan must have a discount.")
