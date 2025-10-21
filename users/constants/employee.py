from jobs.enums import EmployeeJobStatus


PARTICIPATING_STATUSES = [
    EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
    EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
    EmployeeJobStatus.IN_PROGRESS.value,
    EmployeeJobStatus.COMPLETED.value,
]
