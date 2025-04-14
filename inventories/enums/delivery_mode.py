from enum import StrEnum


class DeliveryMode(StrEnum):
    """
    Enum for delivery mode.
    """

    SELF_PICK_UP = "Self Pick-Up"
    DELIVERY = "Dilevery"


DELIVERY_MODE_CHOICES = [(mode.value, mode.value) for mode in DeliveryMode]
