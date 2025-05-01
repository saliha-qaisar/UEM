from enum import StrEnum


class ItemAssignmentStatus(StrEnum):
    """
    Enum for item status.
    """

    PENDING_PAYMENT = "Pending Payment"
    PAID = "Paid"
    ASSIGNED_TO_DELIVERY = "Assigned to Delivery"
    ASSIGNED = "Assigned to Worker"
    UNUSED = "Unused"
    USED = "Used"
    REQUESTED_RETURNED = "Requested Returned"
    RETURNED = "Returned"
    REFUNDED = "Refunded"
    LOST = "Lost"
    DAMAGED = "Damaged"


ITEM_ASSIGNMENT_STATUS_CHOICES = [
    (type.value, type.value) for type in ItemAssignmentStatus
]
