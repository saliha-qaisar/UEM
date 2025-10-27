from jobs.enums import JobStatus, EmployeeJobStatus

BATCH_SIZE = 5

day_mapping = {
    0: "monday",
    1: "tuesday",
    2: "wednesday",
    3: "thursday",
    4: "friday",
    5: "saturday",
    6: "sunday",
}


month_mapping = {
    1: "january",
    2: "february",
    3: "march",
    4: "april",
    5: "may",
    6: "june",
    7: "july",
    8: "august",
    9: "september",
    10: "october",
    11: "november",
    12: "december",
}
MAX_SHIFTS_MONTH = 3

CLIENT_JOB_PRIVATE_ACTION = [
    "client_jobs",
    "client_job",
    "update_job_schedule",
]

EMPLOYEE_JOB_PRIVATE_ACTION = [
    "employee_jobs",
    "employee_job",
    "get_tracked_employees",
]

COORDINATOR_JOB_PRIVATE_ACTION = [
    "get_jobs_against_type",
    "get_jobs_against_sub_category",
    "get_jobs_against_category",
    "reschedule_job",
    "initiate_refund",
]

CLIENT_VALID_STATUSES = [
    JobStatus.PENDING_SCHEDULING.value,
    JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value,
    JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
    JobStatus.EMPLOYEE_ACCEPTED.value,
    JobStatus.EMPLOYEE_ARRIVING.value,
    JobStatus.IN_PROGRESS.value,
    JobStatus.PENDING_PAYMENT.value,
    JobStatus.PAID.value,
    JobStatus.COMPLETED.value,
    JobStatus.CANCELLED.value,
    JobStatus.ESCALATED_TO_COORDINATOR.value,
    JobStatus.PENDING_RESCHEDULING.value,
]

EMPLOYEE_VALID_STATUSES = [
    EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
    EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
    EmployeeJobStatus.IN_PROGRESS.value,
    EmployeeJobStatus.COMPLETED.value,
    EmployeeJobStatus.CANCELLED.value,
]

EMPLOYEE_PRE_JOB_STATUSES = [
    EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
    EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
    EmployeeJobStatus.IN_PROGRESS.value,
]

EMPLOYEE_POST_JOB_STATUSES = [
    EmployeeJobStatus.COMPLETED.value,
    EmployeeJobStatus.CANCELLED.value,
]
PAID_STATE = [
    JobStatus.PENDING_SCHEDULING,
    JobStatus.PENDING_EMPLOYEE_ASSIGNMENT,
    JobStatus.PENDING_EMPLOYEE_ACCEPTANCE,
    JobStatus.ESCALATED_TO_COORDINATOR,
    JobStatus.EMPLOYEE_ARRIVING,
    JobStatus.EMPLOYEE_ACCEPTED,
    JobStatus.IN_PROGRESS,
    JobStatus.COMPLETED,
    JobStatus.CANCELLED,
    JobStatus.PAID,
    JobStatus.PENDING_RESCHEDULING,
    JobStatus.DISPUTED,
    JobStatus.PENDING_FEEDBACK,
]
TAX_PERCENTAGE = 15

REFUND_REQUIRED_KEYS = ["job", "reason", "type"]

REFUND_OPTIONAL_KEYS = [
    "description",
    "service",
    "additional_services",
    "additional_hours",
    "inventories",
]

REFUND_ITEM_KEYS = [
    "service",
    "additional_hours",
    "additional_services",
    "inventories",
]
SUBSCRIPTION_REQUIRED_KEYS = [
    "name",
    "description",
    "banner",
    "services",
    "plan_type",
    "total_price",
    "discount",
    "flat_price",
    "per_visit_duration",
    "workers_count",
    "frequency_type",
    "visits_count",
    "payment_term",
    "validity",
    "status",
]

SUBSCRIPTION_OPTIONAL_KEYS = []
