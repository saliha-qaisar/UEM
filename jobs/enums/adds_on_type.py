from enum import StrEnum


class AddsOnType(StrEnum):
    """
    Enum for delivery mode.
    """

    SERVICES = "Services"
    HOURS = "Hours"


ADDS_ON_TYPE = [(mode.value, mode.value) for mode in AddsOnType]
