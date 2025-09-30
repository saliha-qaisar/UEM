from enum import StrEnum


class ContractStatus(StrEnum):
    ACTIVE = "Active"
    INACTIVE = "InActive"


CONTRACT_STATUS_CHOICES = [(type.value, type.value) for type in ContractStatus]
