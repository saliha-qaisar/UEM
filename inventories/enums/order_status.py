from enum import StrEnum


class OrderStatus(StrEnum):
    """
    Enum for common order-related statuses.
    """

    Pending = "pending"
    Partially_Received = "partially_received"
    Received = "received"
    Cancelled = "cancelled"


ORDER_STATUS_CHOICES = [(status.value, status.value) for status in OrderStatus]
