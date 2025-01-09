from django.db import models
from django.core.validators import MinValueValidator
from rest_framework.exceptions import ValidationError

from users.models import Timestamp
from jobs.models import Package
from jobs.enums import (
    SUBSCRIPTION_TYPE_CHOICES,
    PAYMENT_METHOD_CHOICES,
    RECURRANCE_PATTERN_CHOICES,
)


class Subscription(Timestamp):
    """
    Model to represent  SUbscription

    """

    name = models.CharField(max_length=100)
    package = models.ForeignKey(
        Package, on_delete=models.CASCADE, related_name="subscriptions", null=True
    )
    type = models.CharField(
        max_length=100, choices=SUBSCRIPTION_TYPE_CHOICES, default="Fixed"
    )
    payment_method = models.CharField(
        max_length=100, choices=PAYMENT_METHOD_CHOICES, default="Prepaid"
    )
    validity = models.IntegerField(
        default=0, validators=[MinValueValidator(0)], null=True, blank=True
    )
    price = models.FloatField(
        default=0.0, validators=[MinValueValidator(0.0)], null=True, blank=True
    )
    discount = models.FloatField(
        default=0.0, validators=[MinValueValidator(0.0)], null=True, blank=True
    )
    coupon_code = models.CharField(max_length=100, null=True, blank=True)
    recurrance_pattern = models.CharField(
        max_length=100, choices=RECURRANCE_PATTERN_CHOICES, default="Monthly"
    )

    def __str__(self):
        return self.name

    def clean(self):
        if self.type == "Fixed" and self.validity == 0:
            raise ValidationError("Fixed subscriptions must have a validity period.")
        if self.type == "Fixed" and self.price == 0.0:
            raise ValidationError("Fixed subscriptions must have a price.")
        if self.type == "On-Demand" and self.discount == 0.0:
            raise ValidationError("On-Demand subscriptions must have a discount.")
