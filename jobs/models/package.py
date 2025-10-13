from django.db import models
from django.core.validators import MinValueValidator
from rest_framework.exceptions import ValidationError

from users.models.timestamp import Timestamp
from jobs.enums import (
    SUBSCRIPTION_PLAN_TYPE_CHOICES,
    SubscriptionPlanType,
    SUBSCRIPTION_PAYMENT_METHOD_CHOICES,
    SubscriptionPaymentMethod,
    FREQUENCY_PATTERN_CHOICES,
    FrequencyPattern,
    PackageStatus,
    PACKAGE_STATUS_CHOICES,
)


class PackageService(models.Model):
    package = models.ForeignKey("Package", on_delete=models.CASCADE)
    segregation = models.ForeignKey("SegregationType", on_delete=models.CASCADE)

    duration_hours = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        default=1,
        help_text="Duration (in hours) per visit for this service.",
    )
    workers_count = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        default=1,
        help_text="Number of workers required for this service.",
    )

    class Meta:
        unique_together = ("package", "segregation")

    def __str__(self):
        return f"{self.package.name} → {self.segregation.name}"


class Package(Timestamp):
    """
    Flat-rate subscription plan configured by a Coordinator.
    Visibility is controlled via publish_state + is_enabled.
    Validity is defined via validity_days (plan duration once subscribed).
    """

    coordinator = models.ForeignKey(
        "users.Coordinator",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subscription_plans",
    )
    name = models.CharField(max_length=180, unique=True)
    description = models.TextField(blank=True, null=True)

    plan_type = models.CharField(
        max_length=20,
        choices=SUBSCRIPTION_PLAN_TYPE_CHOICES,
        default=SubscriptionPlanType.Premium,
    )

    services = models.ManyToManyField(
        "SegregationType", related_name="package", blank=True, through="PackageService"
    )
    total_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0.0
    )
    discount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0.0
    )
    flat_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0.0
    )

    per_visit_duration = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Duration of each visit in Hours.",
        default=1,
    )
    workers_count = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1)]
    )

    frequency_type = models.CharField(
        max_length=20,
        choices=FREQUENCY_PATTERN_CHOICES,
        default=FrequencyPattern.ONE_TIME,
    )

    visits_count = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Total number of visits included during the validity period.",
        default=1,
    )

    payment_term = models.CharField(
        max_length=30,
        choices=SUBSCRIPTION_PAYMENT_METHOD_CHOICES,
        default=SubscriptionPaymentMethod.ONE_TIME,
    )

    validity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="How long the subscription remains valid from start date in terms of weeks.",
        default=1,
    )
    status = models.CharField(
        max_length=30,
        choices=PACKAGE_STATUS_CHOICES,
        default=PackageStatus.DRAFT.value,
    )

    def __str__(self) -> str:
        return f"{self.name}"
