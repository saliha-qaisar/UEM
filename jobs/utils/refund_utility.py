from inventories.models.item_assignment import ItemAssignment, ItemAssignmentStatus
from inventories.models.item import Item
from jobs.models import Refund, Job
from jobs.enums import AddsOnStatus, AddsOnType, RefundStatus


def get_refundable_unused_inventory(job):
    """Get unused inventory items that can be refunded"""

    unused_inventory = ItemAssignment.objects.filter(
        inventory_request__job=job, status=ItemAssignmentStatus.UNUSED.value
    )

    refundable_items = unused_inventory.filter(
        refund_items__isnull=True
    ).select_related(
        'inventory_request',
        'inventory_request__item_instance',
        'inventory_request__item_instance__batch',
        'inventory_request__item_instance__batch__item',
    )
    return refundable_items


def get_refundable_used_inventory(job):
    """Get used inventory items that can be refunded"""

    used_inventory = ItemAssignment.objects.filter(
        inventory_request__job=job, status=ItemAssignmentStatus.USED.value
    )

    refundable_items = used_inventory.filter(refund_items__isnull=True).select_related(
        'inventory_request',
        'inventory_request__item_instance',
        'inventory_request__item_instance__batch',
        'inventory_request__item_instance__batch__item',
    )
    return refundable_items
