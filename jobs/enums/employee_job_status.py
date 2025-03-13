from enum import StrEnum


class EmployeeJobStatus(StrEnum):
    EMPLOYEE_ARRIVING = "Employee Arriving"
    EMPLOYEE_ACCEPTED = "Employee Accepted"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    ESCALATED_TO_COORDINATOR = "Manual Reassignment"


EMPLOYEE_JOB_STATUS_CHOICES = [(type.value, type.value) for type in EmployeeJobStatus]
