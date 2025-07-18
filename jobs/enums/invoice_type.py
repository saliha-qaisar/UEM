from enum import StrEnum


class InvoiceType(StrEnum):
    SERVICE = "Service"
    ADDITIONAL_SERVICE = "Additional Service"
    ADDITIONAL_HOURS = "Additional Hours"
    INVENTORY = "Inventory"


INVOICE_TYPE_CHOICES = [(status.value, status.value) for status in InvoiceType]
