from enum import StrEnum


class ContractPaymentTerms(StrEnum):
    UPFRONT_ONE_TIME_PAYMENT = "Upfront (One-Time Payment)"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"


CONTRACT_PAYMENT_TERMS_CHOICES = [
    (term.value, term.value) for term in ContractPaymentTerms
]
