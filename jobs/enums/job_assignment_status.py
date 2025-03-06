from enum import StrEnum


class JobAssignmentStatus(StrEnum):
    PENDING = "Pending Request"
    ACCEPTED = "Accepted"
    REJECTED = "Job Requested"


JOB_ASSIGNMENT_STATUS_CHOICES = [
    (type.value, type.value) for type in JobAssignmentStatus
]
