from enum import StrEnum


class DisputeType(StrEnum):
    SERVICE = 'Service'
    ADD_ON_HOURS = 'Adds On Hours'
    ADD_ON_SERVICES = 'Adds On Services'
    INVENTORY = 'Inventory'


DISPUTE_TYPE_CHOICES = [(type.value, type.value) for type in DisputeType]
