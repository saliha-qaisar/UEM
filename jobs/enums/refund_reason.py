from enum import StrEnum


class RefundReason(StrEnum):
    UNUSED_INVENTORY = "Unused Inventory"
    REJECTED_INVENTORY_REQUEST = "Rejected Inventory Request"
    CANCELLED_JOB = "Cancelled Job"
    DISPUTED_JOB = "Disputed Job"
    CANCELLED_AND_DISPUTED = "Cancelled & Disputed"
    COMPLETED_AND_DISPUTED = "Completed & Disputed"
    OTHER = "Other"


REFUND_REASON_CHOICES = [(reason.value, reason.value) for reason in RefundReason]
