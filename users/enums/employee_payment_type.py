from enum import StrEnum


class EmployeePaymentType(StrEnum):
    MONTHLY = "Monthly"
    HOURLY = "Hourly"
    PER_DAY = "Per Day"
    PERCENTAGE_PER_JOB = "Percentage per Job Cost"


EMPLOYEE_PAYMENT_TYPE_CHOICES = [
    (type.value, type.value) for type in EmployeePaymentType
]
