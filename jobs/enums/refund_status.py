from enum import StrEnum


class RefundStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    COMPLETED = "COMPLETED"


REFUND_STATUS_CHOICES = [
    (refund_status.value, refund_status.value) for refund_status in RefundStatus
]
