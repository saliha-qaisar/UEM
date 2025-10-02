from inventories.constants import LOW_STOCK_THRESHOLDS

# Keep track of the last notified threshold for each item
last_threshold_notified: dict[int, int] = {}


def get_available_stock(item_id: int) -> int:

    from inventories.enums import ItemStatus
    from inventories.models import ItemInstance

    return ItemInstance.objects.filter(
        batch__item_id=item_id,
        status=ItemStatus.UNASSIGNED.value,
    ).count()


def notify_low_stock_on_change(item) -> None:
    """
    Notify coordinators when an item's stock crosses predefined thresholds downward.
    Only notifies once per threshold until stock recovers above the highest threshold.
    Handles cases where stock jumps over multiple thresholds in a single update.
    """
    from notifications.utils import push_notification_to_coordinators

    current_stock = get_available_stock(item.id)
    last_notified = last_threshold_notified.get(item.id)

    if current_stock > LOW_STOCK_THRESHOLDS[0]:
        if last_notified is not None:
            last_threshold_notified.pop(item.id)
        return

    for threshold in LOW_STOCK_THRESHOLDS:

        if current_stock <= threshold:
            if last_notified is None or threshold < last_notified:
                push_notification_to_coordinators(
                    title="Low Stock Alert!",
                    message=f"Low Stock: '{item.name}' (ID: {item.id}) - Remaining Quantity {current_stock}",
                    type="LOW_STOCK",
                    data_id=item.id,
                )
                last_threshold_notified[item.id] = threshold
                break
