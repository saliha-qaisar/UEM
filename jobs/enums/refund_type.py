from enum import StrEnum


class RefundType(StrEnum):
    INVENTORY = "Inventory"
    SERVICE = "Service"
    ADDITIONAL_HOURS = "Additional Hours"
    ADDITIONAL_SERVICE = "Additional Service"
    JOB_MULTISELECTION = "Job Refund - Multiselection"


REFUND_TYPE_CHOICES = [
    (refund_type.value, refund_type.value) for refund_type in RefundType
]
