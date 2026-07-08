from enum import StrEnum


class UserStatus(StrEnum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"
    OFF_BOARDED = "Offboarded"
    ON_BOARDED = "Onboarded"


USER_STATUS_CHOICES = [(type.value, type.value) for type in UserStatus]
