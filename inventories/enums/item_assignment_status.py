from enum import StrEnum


class ItemAssignmentStatus(StrEnum):
    """
    Enum for item status.
    """

    ASSIGNED = "Assigned"
    UNUSED = "Unused"
    USED = "Used"
    RETURNED = "Returned"
    REFUNDED = "Refunded"
    LOST = "Lost"
    DAMAGED = "Damaged"


ITEM_ASSIGNMENT_STATUS_CHOICES = [
    (type.value, type.value) for type in ItemAssignmentStatus
]
