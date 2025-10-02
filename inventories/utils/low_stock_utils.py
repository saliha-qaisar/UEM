from typing import Optional


ALERT_THRESHOLD = 30


def get_available_count_for_item(item_id: int) -> int:

    from inventories.models import ItemInstance
    from inventories.enums import ItemStatus

    return ItemInstance.objects.filter(
        batch__item_id=item_id,
        status=ItemStatus.UNASSIGNED.value,
    ).count()


def notify_low_stock_on_change(item) -> None:

    from notifications.utils import push_notification_to_coordinators

    available_count = get_available_count_for_item(item.id)

    if available_count <= ALERT_THRESHOLD:
        push_notification_to_coordinators(
            title="Low Stock Alert!",
            message=f"Low Stock: {item.name} (ID: {item.id}) - Remaining Quantity: {available_count}",
            type="LOW_STOCK",
            data_id=item.id,
        )
