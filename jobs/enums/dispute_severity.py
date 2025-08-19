from enum import StrEnum


class DisputeSeverity(StrEnum):
    CRITICAL = 'Critical'
    HIGH = 'High'
    LOW = 'Low'


DISPUTE_SEVERITY_CHOICES = [(type.value, type.value) for type in DisputeSeverity]
