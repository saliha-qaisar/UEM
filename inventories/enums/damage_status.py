from enum import StrEnum


class DamageStatus(StrEnum):
    """
    Enum for damage report status.
    """

    DAMAGED = "Damaged"
    RESOLVED = "Resolved"


DAMAGE_STATUS_CHOICES = [(status.value, status.value) for status in DamageStatus]
