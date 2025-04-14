from enum import StrEnum


class InventoryDeliveryStatus(StrEnum):
    """
    Enum for inventory Delivery status.
    """

    ASSIGNNED = "Assigned"
    PICKED = "Picked"
    DELIVERED = "Delivered"
    CANCELLED = "Cancelled"


INVENTORY_DELIVERY_STATUS_CHOICES = [
    (type.value, type.value) for type in InventoryDeliveryStatus
]
