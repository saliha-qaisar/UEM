from enum import StrEnum


class PaymentMode(StrEnum):
    """
    Enum for payment modes.
    """

    CASH = "Cash"
    BANK_TRANSFER = "Bank Transfer"
    CHEQUE = "Cheque"


PAYMENT_MODE_CHOICES = [(mode.value, mode.value) for mode in PaymentMode]
