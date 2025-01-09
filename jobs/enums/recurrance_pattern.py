from enum import StrEnum


class ReccurancePattern(StrEnum):
    Monthly = "monthly"
    Weekly = "weekly"
    ByMonthly = "By-Monthly"
    ByWeekly = "By-Weekly"
    Dynamic = "Dynamic"


RECURRANCE_PATTERN_CHOICES = [(type.value, type.value) for type in ReccurancePattern]
