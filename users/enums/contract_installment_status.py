from enum import StrEnum


class ContractInstallmentStatus(StrEnum):
    INITIAL = "--"
    ACTIVE = "Active"
    PENDING = "Pending Payment"
    UNPAID = "Unpaid"
    PAID = "Paid"


CONTRACT_INSTALLMENT_STATUS_CHOICES = [
    (tag.value, tag.value) for tag in ContractInstallmentStatus
]
