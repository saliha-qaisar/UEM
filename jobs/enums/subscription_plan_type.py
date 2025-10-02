from enum import StrEnum


class SubscriptionPlanType(StrEnum):
    Seasonal = "Seasonoal"
    Exclusive = "Exclusive"
    Premium = "Premium"


SUBSCRIPTION_PLAN_TYPE_CHOICES = [
    (type.value, type.value) for type in SubscriptionPlanType
]
