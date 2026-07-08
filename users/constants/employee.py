from jobs.enums import EmployeeJobStatus


PARTICIPATING_STATUSES = [
    EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
    EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
    EmployeeJobStatus.IN_PROGRESS.value,
    EmployeeJobStatus.COMPLETED.value,
]

PARTICIPATING_STATUSES_TOTAL_JOBS = [
    EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
    EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
    EmployeeJobStatus.EMPLOYEE_REJECTED.value,
    EmployeeJobStatus.IN_PROGRESS.value,
    EmployeeJobStatus.COMPLETED.value,
    EmployeeJobStatus.CANCELLED.value,
]
