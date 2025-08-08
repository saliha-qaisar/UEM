from enum import StrEnum


class AddsOnStatus(StrEnum):
    PENDING_PAYMENT = "Pending Payment"
    PAID = "Payment Successfully Processed"
    CANCELLED = "Cancelled"
    FAILED = "Failed"


ADDS_ON_STATUS_CHOICES = [(type.value, type.value) for type in AddsOnStatus]
