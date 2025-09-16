from enum import StrEnum


class RefundType(StrEnum):
    INVENTORY = "INVENTORY"
    SERVICE = "SERVICE"
    FULL_JOB = "FULL_JOB"


REFUND_TYPE_CHOICES = [
    (refund_type.value, refund_type.value) for refund_type in RefundType
]
