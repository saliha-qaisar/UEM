from enum import StrEnum


class SoftDeleteStatus(StrEnum):
    """
    Enum for soft delete status.
    """

    PENDING = 'Pending'
    APPROVED = 'Approved'
    REJECTED = 'Rejected'


SOFT_DELETE_STATUS_CHOICES = [(type.value, type.value) for type in SoftDeleteStatus]
