from enum import StrEnum


class DisputeStatus(StrEnum):
    ACTIVE = 'Active'
    IN_REVIEW = 'In Review'
    RESOLVED = 'Resolved'


DISPUTE_STATUS_CHOICES = [(type.value, type.value) for type in DisputeStatus]
