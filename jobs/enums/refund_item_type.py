from enum import StrEnum


class RefundItemType(StrEnum):
    INVENTORY = "Inventory"
    SERVICE = "Service"
    ADDITIONAL_HOURS = "Additional Hours"
    ADDITIONAL_SERVICE = "Additional Service"


REFUND_ITEM_TYPE_CHOICES = [
    (refund_type.value, refund_type.value) for refund_type in RefundItemType
]
