from enum import StrEnum


class DisputeReason(StrEnum):
    WORKER_NOT_ARRIVED = 'Worker not arrived'
    SERVICE = 'Service'
    INVENTORY = 'Inventory'
    ADD_ONS = 'Add_ons'
    OTHER = 'Other'


DISPUTE_REASON_CHOICES = [(type.value, type.value) for type in DisputeReason]
