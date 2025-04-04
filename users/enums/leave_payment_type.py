from enum import StrEnum


class LeavesPaymentType(StrEnum):
    PAID = "Paid"
    UNPAID = "UnPaid"


LEAVES_PAYMENT_TYPE_CHOICES = [(type.value, type.value) for type in LeavesPaymentType]
