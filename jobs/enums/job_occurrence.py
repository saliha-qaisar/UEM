from enum import StrEnum


class JobOccurrenceType(StrEnum):
    ONE_TIME = "One Time"
    RECURRING = "Recurring"


JOB_OCCURRENCE_TYPE_CHOICES = [(type.value, type.value) for type in JobOccurrenceType]
