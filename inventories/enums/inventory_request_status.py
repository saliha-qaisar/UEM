from enum import StrEnum


class InventoryRequestStatus(StrEnum):
    """
    Enum for invenntory request status.
    """

    PENDING_PAYMENT = "Pending Payment"
    PAID = "Paid"
    ASSIGNNED = "Assigned"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    DELIVERED = "Delivered"
    CANCELLED = "Cancelled"


INVENTORY_REQUEST_STATUS_CHOICES = [
    (type.value, type.value) for type in InventoryRequestStatus
]
