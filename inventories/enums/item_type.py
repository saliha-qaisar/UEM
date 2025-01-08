from enum import StrEnum


class ItemType(StrEnum):
    """
    Enum for item type.
    """

    TOOL = "Tool"
    STOCK = "Stock"


ITEM_TYPE_CHOICES = [(type.value, type.value) for type in ItemType]
