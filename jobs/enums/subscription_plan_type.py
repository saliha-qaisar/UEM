from enum import StrEnum


class SubscriptionPlanType(StrEnum):
    ON_DEMAND = "On-Demand"
    FIXED = "Fixed"


SUBSCRIPTION_PLAN_TYPE_CHOICES = [
    (type.value, type.value) for type in SubscriptionPlanType
]
