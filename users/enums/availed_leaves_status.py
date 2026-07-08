from enum import StrEnum


class AvailedLeavesStatus(StrEnum):
    APPROVED = "Approved"
    REJECTED = "Rejected"
    PENDING = "Pending"


AVAILED_LEAVES_STATUS_CHOICES = [
    (type.value, type.value) for type in AvailedLeavesStatus
]
