from enum import StrEnum


class UserRole(StrEnum):
    CONTRACTED = "Contracted"
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"


USER_ROLE_CHOICES = [(type.value, type.value) for type in UserRole]
