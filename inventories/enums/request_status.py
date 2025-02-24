from enum import StrEnum


class RequestStatus(StrEnum):
    """
    Enum for soft delete status.
    """

    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"


REQUEST_CHOICES = [(type.value, type.value) for type in RequestStatus]
