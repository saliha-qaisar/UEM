from enum import StrEnum


class InventoryReturnStatus(StrEnum):
    """
    Enum for invenntory request status.
    """

    PENDING = "Pending"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"
    RETURNED = "Returned"


INVENTORY_RETURN_STATUS_CHOICES = [
    (type.value, type.value) for type in InventoryReturnStatus
]
