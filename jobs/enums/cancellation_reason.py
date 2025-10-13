from enum import StrEnum


class CancellationReason(StrEnum):
    """
    Enum for delivery mode.
    """

    NO_SHOW = "Client not present on site"
    DELAY = "Current job is taking longer than expected"
    LEAVE = "Worker is on leave"
    SUBSCRIPTION_CANCELLATION = "Subscription cancellation"
