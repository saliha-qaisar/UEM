from enum import StrEnum


class SubscriptionType(StrEnum):
    ON_DEMAND = "On-Demand"
    FIXED = "Fixed"


SUBSCRIPTION_TYPE_CHOICES = [(type.value, type.value) for type in SubscriptionType]
