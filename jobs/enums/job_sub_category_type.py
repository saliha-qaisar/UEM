from enum import StrEnum


class JobSubType(StrEnum):
    HOURLY = "hourly"
    FIXED = "fixed"


JOB_SUB_TYPE_CHOICES = [(type.value, type.value) for type in JobSubType]
