from enum import StrEnum


class SubscriptionStatus(StrEnum):
    DRAFT = "Draft"
    PUBLISHED = "Published"
    ACTIVE = "Active"
    INACTIVE = "Inactive"


SUBSCRIPTION_STATUS_CHOICES = [(type.value, type.value) for type in SubscriptionStatus]
