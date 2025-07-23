from enum import StrEnum


class PaymentStatus(StrEnum):
    INITIATED = "Initiated"
    SUCCESS = "Success"
    FAILED = "Failed"


PAYMENT_STATUS_CHOICES = [(status.value, status.value) for status in PaymentStatus]
