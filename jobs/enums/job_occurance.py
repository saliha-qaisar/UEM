from enum import StrEnum


class JobOccuranceType(StrEnum):
    ONE_TIME = "One Time"
    RECURRING = "Recurring"


JOB_OCCURANCE_TYPE_CHOICES = [(type.value, type.value) for type in JobOccuranceType]
