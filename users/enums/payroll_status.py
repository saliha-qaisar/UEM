from enum import StrEnum


class PayrollStatus(StrEnum):
    PAID = "PAID"
    UNPAID = "UNPAID"


PAYROLL_STATUS_CHOICES = [(type.value, type.value) for type in PayrollStatus]
