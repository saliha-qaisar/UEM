from enum import StrEnum


class RefundStatus(StrEnum):
    PENDING = "Pending"
    IN_PROGRESS = "In Progress"
    NOT_APPLICABLE = "Not Applicable"
    PROCESSED = "Processed"
    FAILED = "Failed"


REFUND_STATUS_CHOICES = [
    (refund_status.value, refund_status.value) for refund_status in RefundStatus
]
