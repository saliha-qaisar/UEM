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
    SubscriptionStatus,
    SUBSCRIPTION_STATUS_CHOICES,
)


class Plan(Timestamp):
    """
    Flat-rate subscription plan configured by a Coordinator.
    Visibility is controlled via publish_state + is_enabled.
    Validity is defined via validity_days (plan duration once subscribed).
    """

    coordinator = models.ForeignKey(
        "users.Coordinator",
        null=True,
        blank=True,  # optional if you also want this field to be optional in forms/admin
        on_delete=models.SET_NULL,
        related_name="subscription_plans",
    )
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True, null=True)

    plan_type = models.CharField(
        max_length=20,
        choices=SUBSCRIPTION_PLAN_TYPE_CHOICES,
        default=SubscriptionPlanType.Premium,
    )

    services = models.ManyToManyField(
        "SegregationType", related_name="plans", blank=True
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

    validity_days = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="How long the subscription remains valid from start date in terms of weeks.",
        default=1,
    )
    status = models.CharField(
        max_length=30,
        choices=SUBSCRIPTION_STATUS_CHOICES,
        default=SubscriptionStatus.DRAFT.value,
    )

    def __str__(self) -> str:
        return f"{self.name}"
