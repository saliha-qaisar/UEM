from enum import StrEnum


class PayrollType(StrEnum):
    Employee_Payroll = "Employee Payroll"
    Service_Provider_Payroll = "Service Provider Payroll"


PAYROLL_TYPE_CHOICES = [(type.value, type.value) for type in PayrollType]
