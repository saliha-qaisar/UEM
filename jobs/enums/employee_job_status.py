from enum import StrEnum


class EmployeeJobStatus(StrEnum):
    PENDING_REQUEST = "Pending Request"
    EMPLOYEE_ACCEPTED = "Employee Accepted"
    EMPLOYEE_REJECTED = "Employee Rejected"
    EMPLOYEE_ARRIVING = "Employee Arriving"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    ESCALATED_TO_COORDINATOR = "Manual Reassignment"
    INVALID = "Invalid"
    EXPIRED = "Expired"


EMPLOYEE_JOB_STATUS_CHOICES = [(type.value, type.value) for type in EmployeeJobStatus]
