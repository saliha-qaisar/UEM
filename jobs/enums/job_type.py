from enum import StrEnum


class JobType(StrEnum):
    STAND_ALONE = "stand_alone"
    RECURRING = "recurring"


JOB_TYPE_CHOICES = [(type.value, type.value) for type in JobType]
