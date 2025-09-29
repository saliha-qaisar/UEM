from enum import StrEnum


class JobStatus(StrEnum):
    PENDING_SCHEDULING = "Pending Scheduling"
    PENDING_EMPLOYEE_ASSIGNMENT = "Pending Employee Assignment"
    PENDING_EMPLOYEE_ACCEPTANCE = "Pending Employee Acceptance"
    EMPLOYEE_ARRIVING = "Employee Arriving"
    EMPLOYEE_ACCEPTED = "Employee Accepted"
    IN_PROGRESS = "In Progress"
    PENDING_PAYMENT = "Pending Payment"
    PENDING_FEEDBACK = "Pending Feedback"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    PAID = "Payment Successfully Processed"
    ESCALATED_TO_COORDINATOR = "Manual Reassignment"
    PENDING_RESCHEDULING = "Pending Rescheduling"
    FAILED = "Failed"
    DISPUTED = "Disputed"


JOB_STATUS_CHOICES = [(type.value, type.value) for type in JobStatus]
