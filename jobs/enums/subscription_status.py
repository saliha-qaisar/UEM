from enum import StrEnum


class SubscriptionStatus(StrEnum):
    PENDING = "Pending Payment"
    ACTIVE = "Active"
    INACTIVE = "Expired"
    CANCELLED = "Cancelled"
    FAILED = "Failed"


SUBSCRIPTION_STATUS_CHOICES = [(type.value, type.value) for type in SubscriptionStatus]
