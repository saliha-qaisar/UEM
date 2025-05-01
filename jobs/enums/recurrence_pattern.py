from enum import StrEnum


class RecurrencePattern(StrEnum):
    Monthly = "monthly"
    Weekly = "weekly"
    ByMonthly = "By-Monthly"
    ByWeekly = "By-Weekly"
    Dynamic = "Dynamic"


RECURRENCE_PATTERN_CHOICES = [(type.value, type.value) for type in RecurrencePattern]
