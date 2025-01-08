from enum import StrEnum


class CycleType(StrEnum):
    """
    Enum for cycle type.
    """

    DAILY = "Daily"
    WEEKLY = "Weekly"
    BIWEEKLY = "Biweekly"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"
    SEMI_ANNUAL = "Semi-Annual"
    ANNUAL = "Annual"


CYCLE_TYPE_CHOICES = [(type.value, type.value) for type in CycleType]
