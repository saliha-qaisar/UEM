from enum import StrEnum


class EmployeeType(StrEnum):
    CONTRACTOR = "Contractor"
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"


EMPLOYEE_TYPE_CHOICES = [(type.value, type.value) for type in EmployeeType]
