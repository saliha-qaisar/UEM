from jobs.enums import JobStatus

day_mapping = {
    0: "monday",
    1: "tuesday",
    2: "wednesday",
    3: "thursday",
    4: "friday",
    5: "saturday",
    6: "sunday",
}

ios_day_mapper = {
    1: "monday",
    2: "tuesday",
    3: "wednesday",
    4: "thursday",
    5: "friday",
    6: "saturday",
    0: "sunday",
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
    "filter_client_jobs",
    "get_client_job",
]

EMPLOYEE_JOB_PRIVATE_ACTION = [
    "employee_jobs_with_pre_job_statuses",
    "employee_jobs_with_post_job_statuses",
    "get_employee_job",
]

COORDINATOR_JOB_PRIVATE_ACTION = [
    "get_jobs_against_type",
    "get_jobs_against_sub_category",
    "get_jobs_against_category",
]

CLIENT_VALID_STATUSES = [
    JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value, 
    JobStatus.EMPLOYEE_ACCEPTED.value,
    JobStatus.IN_PROGRESS.value,
    JobStatus.PENDING_PAYMENT.value,
    JobStatus.PAID.value,
    JobStatus.COMPLETED.value,
    JobStatus.CANCELLED.value,
]

EMPLOYEE_VALID_STATUSES = [
    JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value, 
    JobStatus.EMPLOYEE_ACCEPTED.value,
    JobStatus.IN_PROGRESS.value,
    JobStatus.PENDING_PAYMENT.value,
    JobStatus.PAID.value,
    JobStatus.COMPLETED.value,
    JobStatus.CANCELLED.value,
    JobStatus.ESCALATED_TO_COORDINATOR.value,
]

EMPLOYEE_PRE_JOB_STATUSES = [
    JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value, 
    JobStatus.EMPLOYEE_ACCEPTED.value,
    JobStatus.IN_PROGRESS.value,
]

EMPLOYEE_POST_JOB_STATUSES = [
    JobStatus.PENDING_PAYMENT.value,
    JobStatus.PAID.value,
    JobStatus.COMPLETED.value,
    JobStatus.CANCELLED.value,
    JobStatus.ESCALATED_TO_COORDINATOR.value,
]
