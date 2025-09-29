from enum import StrEnum

class PaymentTerms(StrEnum):
    UPFRONT = "Upfront"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"
    HALF_YEARLY = "Half-yearly"
    YEARLY = "Yearly"
    CUSTOM = "Custom"


PAYMENT_TERMS_CHOICES = [(tag.value, tag.value) for tag in PaymentTerms]