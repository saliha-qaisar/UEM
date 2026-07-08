from enum import StrEnum


class EmployeeType(StrEnum):
    CONTRACTOR = "Contractor"
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"
    SERVICE_PROVIDER = "Service Provider"


EMPLOYEE_TYPE_CHOICES = [(type.value, type.value) for type in EmployeeType]
