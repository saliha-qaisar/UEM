from enum import StrEnum

class PaymentStatus(StrEnum):
    INITIAL = "--"
    ACTIVE = "Active"
    PENDING = "Pending Payment"
    UNPAID = "Unpaid"
    PAID = "Paid"


PAYMENT_STATUS_CHOICES = [(tag.value, tag.value) for tag in PaymentStatus]
