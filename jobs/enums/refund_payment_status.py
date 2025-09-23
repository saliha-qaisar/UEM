from enum import StrEnum


class RefundPaymentStatus(StrEnum):
    NOT_REQUESTED = "Not Requested"
    REFUND_INITIATED = "Refund Initiated"
    REFUNDED = "Refunded"


REFUND_PAYMENT_STATUS_CHOICES = [
    (type.value, type.value) for type in RefundPaymentStatus
]
