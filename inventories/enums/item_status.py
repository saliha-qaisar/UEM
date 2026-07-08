from enum import StrEnum


class ItemStatus(StrEnum):
    """
    Enum for item status.
    """

    ASSIGNED = "Assigned"
    UNASSIGNED = "Unassigned"
    USED = "Used"
    LOST = "Lost"
    DAMAGED = "Damaged"


ITEM_STATUS_CHOICES = [(type.value, type.value) for type in ItemStatus]
