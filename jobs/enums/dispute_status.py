from enum import StrEnum


class DisputeStatus(StrEnum):
    PENDING = "Pending"
    UNDER_REVIEW = 'Under Review'
    RESOLVED = 'Resolved'


DISPUTE_STATUS_CHOICES = [(type.value, type.value) for type in DisputeStatus]
