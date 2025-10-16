from enum import StrEnum


class JobStatus(StrEnum):
    PENDING_SCHEDULING = "Pending Scheduling"
    PENDING_EMPLOYEE_ASSIGNMENT = "Pending Employee Assignment"
    PENDING_EMPLOYEE_ACCEPTANCE = "Pending Employee Acceptance"
    ESCALATED_TO_COORDINATOR = "Manual Reassignment"

    EMPLOYEE_ARRIVING = "Employee Arriving"
    EMPLOYEE_ACCEPTED = "Employee Accepted"

    IN_PROGRESS = "In Progress"

    PENDING_PAYMENT = "Pending Payment"

    COMPLETED = "Completed"

    CANCELLED = "Cancelled"

    PAID = "Payment Successfully Processed"

    PENDING_RESCHEDULING = "Pending Rescheduling"
    FAILED = "Failed"
    DISPUTED = "Disputed"
    PENDING_FEEDBACK = "Pending Feedback"


JOB_STATUS_CHOICES = [(type.value, type.value) for type in JobStatus]
