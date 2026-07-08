from enum import StrEnum


class DisputeStatus(StrEnum):
    """
    Enum for dispute statuses.
    """

    OPEN = "Open"
    IN_REVIEW = "In Review"
    RESOLVED = "Resolved"
    REJECTED = "Rejected"
    CLOSED = "Closed"


DISPUTE_STATUS_CHOICES = [(status.value, status.value) for status in DisputeStatus]
