from typing import Optional


ALERT_THRESHOLD = 30          
ALERT_STEP = 10                
ALERT_LEVELS = {30, 20, 10, 0}    


def get_available_count_for_item(item_id: int) -> int:
    """
    Count how many instances of an Item are currently available across all its batches.
    """
    from inventories.models import ItemInstance
    
    return ItemInstance.objects.filter(
        batch__item_id=item_id,
        status="Unassigned",
    ).count()


def compute_alert_level(available_count: int) -> Optional[int]:
    """
    Map the available count into a stepped alert level:
      - 31 or above → None (no alert)
      - 21..30 → 30
      - 11..20 → 20
      - 1..10  → 10
      - 0      → 0
    """
    if available_count > ALERT_THRESHOLD:
        return None
    if available_count == 0:
        return 0
    # Round up to nearest ALERT_STEP boundary
    # This ensures 21-30→30, 11-20→20, 1-10→10
    return ((available_count - 1) // ALERT_STEP + 1) * ALERT_STEP


def should_alert_on_transition(available_count_before: int, available_count_after: int) -> bool:
    """
    Fire only when we move into a new, lower alert level (30, 20, 10, 0).
    """
    print("we are in alert transition")
    before_level = compute_alert_level(available_count_before)
    after_level = compute_alert_level(available_count_after)
    print("Before level:", before_level, "After level:", after_level)
    print(after_level in ALERT_LEVELS and after_level != before_level)
    return after_level in ALERT_LEVELS and after_level != before_level


def notify_low_stock_on_change(item, change_amount: int) -> None:
    """
    Stateless helper for one-line usage at call sites.
    - change_amount: negative for consumption/damage (-1), positive for restock/return (+1).
    - Reads the current (post-change) availability, infers the previous availability,
      and triggers an alert if we just crossed into a new alert level.
    """
    from notifications.utils import push_notification_to_coordinators

    print("This is in notify_low_stock_on_change")
    
    available_after = get_available_count_for_item(item.id)
    available_before = max(available_after - change_amount, 0)

    print("Available before:", available_before, "Available after:", available_after)

    if should_alert_on_transition(available_before, available_after):
        push_notification_to_coordinators(
            title="Low Stock Level!",
            message=f"Low Stock: {item.name} (ID: {item.id}) - Remaining Quantity: {available_after}",
            type="LOW_STOCK",
            data_id=item.id,
        )