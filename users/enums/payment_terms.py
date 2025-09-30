from enum import StrEnum


class PaymentTerms(StrEnum):
    UPFRONT_ONE_TIME_PAYMENT = "Upfront (One-Time Payment)"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"


PAYMENT_TERMS_CHOICES = [(term.value, term.value) for term in PaymentTerms]
