from enum import StrEnum


class OrderStatus(StrEnum):
    """
    Enum for common order-related statuses.
    """

    ORDER_PLACED = "Order Placed"
    PROCESSING = "Processing"
    DISPATCHED = "Dispatched"
    DELIVERED = "Delivered"
    CANCELLED = "Cancelled"


ORDER_STATUS_CHOICES = [(status.value, status.value) for status in OrderStatus]
