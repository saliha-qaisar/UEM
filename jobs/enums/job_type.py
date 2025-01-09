from enum import StrEnum


class JobType(StrEnum):
    ONE_TIME = "One Time"
    RECURRING = "Recurring"


JOB_TYPE_CHOICES = [(type.value, type.value) for type in JobType]
