from enum import StrEnum


class PaymentMethod(StrEnum):
    POST_PAID = "postpaid"
    PRE_PAID = "prepaid"


PAYMENT_METHOD_CHOICES = [(type.value, type.value) for type in PaymentMethod]
