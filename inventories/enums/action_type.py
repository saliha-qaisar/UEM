from enum import StrEnum


class ActionType(StrEnum):
    """
    Enum for action types in VendorBillingHistory.
    """

    CREATED = "Created"
    UPDATED = "Updated"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    CANCELLED = "Cancelled"
    PAID = "Paid"
    REFUNDED = "Refunded"


ACTION_TYPE_CHOICES = [(action.value, action.value) for action in ActionType]
