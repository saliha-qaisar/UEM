from enum import StrEnum


class FrequencyPattern(StrEnum):
    ONE_TIME = "One Time"
    WEEKLY = "Weekly"
    BI_WEEKLY = "Bi-Weekly"
    TWICE_WEEK = "Twice a Week"
    MONTHLY = "Monthly"


FREQUENCY_PATTERN_CHOICES = [(type.value, type.value) for type in FrequencyPattern]
