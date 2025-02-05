from enum import StrEnum


class UserStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    OFF_BOARDED = "off_boarded"
    ON_BOARDED = "on_boarded"


USER_STATUS_CHOICES = [(type.value, type.value) for type in UserStatus]
