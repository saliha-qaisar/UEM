from enum import StrEnum


class PaymentStatus(StrEnum):
    """
    Enum for common payment statuses.
    """

    PENDING = "Pending"
    COMPLETED = "Completed"
    FAILED = "Failed"
    PARTIALLY_PAID = "Partially Paid"
    REFUNDED = "Refunded"
    CANCELLED = "Cancelled"


PAYMENT_STATUS_CHOICES = [(status.value, status.value) for status in PaymentStatus]
