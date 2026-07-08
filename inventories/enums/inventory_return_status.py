from enum import StrEnum


class InventoryReturnStatus(StrEnum):
    """
    Enum for inventory request status.
    """

    PENDING = "Pending"
    RETURNED = "Received"
    NOT_RETURNED = "Not Received"


INVENTORY_RETURN_STATUS_CHOICES = [
    (type.value, type.value) for type in InventoryReturnStatus
]
