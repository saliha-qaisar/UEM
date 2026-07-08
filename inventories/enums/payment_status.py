from enum import StrEnum


class PaymentStatus(StrEnum):
    """
    Enum for common payment statuses.
    """

    PENDING = "Pending"
    COMPLETED = "Completed"
    FAILED = "Failed"
    PARTIALLY_PAID = "Partially Paid"
    PAID = "Paid"
    REFUNDED = "Refunded"
    CANCELLED = "Rejected"


PAYMENT_STATUS_CHOICES = [(status.value, status.value) for status in PaymentStatus]
