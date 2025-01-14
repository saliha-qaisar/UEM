from enum import StrEnum


class JobType(StrEnum):
    HOURLY = "Hourly"
    FIXED = "Fixed"


JOB_TYPE_CHOICES = [(type.value, type.value) for type in JobType]
