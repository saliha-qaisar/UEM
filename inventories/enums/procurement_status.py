from enum import StrEnum


class ProcurementStatus(StrEnum):
    """
    Enum for procurement status specific to orders.
    """

    ORDER_PLACED = "Order Placed"
    IN_PROGRESS = "In Progress"
    DISPATCHED = "Dispatched"
    DELIVERED = "Delivered"
    PARTIALLY_DELIVERED = "Partially Delivered"
    RECEIVED = "Received"
    COMPLETED = "Completed"


PROCUREMENT_STATUS_CHOICES = [
    (status.value, status.value) for status in ProcurementStatus
]
