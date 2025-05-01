from enum import StrEnum


class OrderStatus(StrEnum):
    """
    Enum for common order-related statuses.
    """

    Pending = "Pending"
    Partially_Received = "Partially Received"
    Received = "Received"
    Cancelled = "Cancelled"


ORDER_STATUS_CHOICES = [(status.value, status.value) for status in OrderStatus]
