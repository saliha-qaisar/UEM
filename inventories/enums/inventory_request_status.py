from enum import StrEnum


class InventoryRequestStatus(StrEnum):
    """
    Enum for invenntory request status.
    """

    PENDING_PAYMENT = "Pending Payment"
    PENDING_ASSIGNMENT = "Pending Assignment"
    ASSIGNED_DELIEVERY = "Assigned Delivery"
    ASSIGNED_WORKER = "Assigned Worker"
    REJECTED = "Rejected"
    RETURNED = "Returned"


INVENTORY_REQUEST_STATUS_CHOICES = [
    (type.value, type.value) for type in InventoryRequestStatus
]
