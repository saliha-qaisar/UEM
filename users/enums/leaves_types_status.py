from enum import StrEnum


class LeavesTypesStatus(StrEnum):
    ACTIVE = "Active"
    INACTIVE = "Disable"


LEAVES_TYPE_STATUS_CHOICES = [(type.value, type.value) for type in LeavesTypesStatus]
