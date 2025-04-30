from enum import StrEnum


class InventoryReturnStatus(StrEnum):
    """
    Enum for invenntory request status.
    """

    PENDING = "Pending"
    RETURNED = "Recieved"
    NOT_RETURNED = "Not Recieved"


INVENTORY_RETURN_STATUS_CHOICES = [
    (type.value, type.value) for type in InventoryReturnStatus
]
