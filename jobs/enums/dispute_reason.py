from enum import StrEnum


class DisputeReason(StrEnum):
    WORKER_NOT_ARRIVED = 'Worker not arrived'
    PAYMENT_ISSUE = 'Payment issue'
    OTHER = 'Other'


DISPUTE_REASON_CHOICES = [(type.value, type.value) for type in DisputeReason]
