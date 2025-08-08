from enum import StrEnum


class InvoiceStatus(StrEnum):
    PENDING = "Pending"
    COMPLETED = "Completed"
    FAILED = "Failed"
    PARTIALLY_PAID = "Partially Paid"
    PAID = "Paid"
    REFUNDED = "Refunded"
    CANCELLED = "Rejected"
    EXPIRED = "Expired"


INVOICE_STATUS_CHOICES = [(status.value, status.value) for status in InvoiceStatus]
