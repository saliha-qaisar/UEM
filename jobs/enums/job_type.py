from enum import StrEnum


class JobType(StrEnum):
    STAND_ALONE = "Stand Alone"
    RECURRING = "Recurring"


JOB_TYPE_CHOICES = [(type.value, type.value) for type in JobType]
