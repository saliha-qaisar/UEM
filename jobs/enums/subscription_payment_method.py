from enum import StrEnum


class SubscriptionPaymentMethod(StrEnum):
    POST_PAID = "postpaid"
    PRE_PAID = "prepaid"


SUBSCRIPTION_PAYMENT_METHOD_CHOICES = [
    (type.value, type.value) for type in SubscriptionPaymentMethod
]
