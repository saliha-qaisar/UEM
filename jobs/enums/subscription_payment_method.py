from enum import StrEnum


class SubscriptionPaymentMethod(StrEnum):
    ONE_TIME = "One Time"


SUBSCRIPTION_PAYMENT_METHOD_CHOICES = [
    (type.value, type.value) for type in SubscriptionPaymentMethod
]
