from inventories.models.item_assignment import ItemAssignment, ItemAssignmentStatus
from inventories.models.item import Item
from jobs.models import Refund, Job
from jobs.enums import AddsOnStatus, AddsOnType, RefundStatus


from inventories.models.item_assignment import ItemAssignmentStatus
from inventories.utils import get_used_inventory_of_job, get_unused_inventory_of_job


def get_refundable_unused_inventory(job):
    """Get unused inventory items that can be refunded"""
    unused_inventory = get_unused_inventory_of_job(job).filter(
        status=ItemAssignmentStatus.UNUSED.value
    )
    refundable_items = unused_inventory.filter(
        refund_items__isnull=True
    ).select_related(
        'inventory_request',
        'item_instance',
        'item_instance__batch',
        'item_instance__batch__item',
    )
    return refundable_items


def get_refundable_used_inventory(job):
    """Get used inventory items that can be refunded"""
    used_inventory = get_used_inventory_of_job(job).filter(
        status=ItemAssignmentStatus.USED.value
    )
    refundable_items = used_inventory.filter(refund_items__isnull=True).select_related(
        'inventory_request',
        'item_instance',
        'item_instance__batch',
        'item_instance__batch__item',
    )
    return refundable_items


def get_refundable_addon_hours_for_job(job):
    """Get add-on hours that can be refunded for a job"""
    return job.add_on_services.filter(
        adds_on_type=AddsOnType.HOURS.value,
        status=AddsOnStatus.PAID.value,
        refund_additional_services__isnull=True,
    ).select_related('requested_by')


def get_refundable_addon_services_for_job(job):
    """Get add-on services that can be refunded for a job"""
    return job.add_on_services.filter(
        adds_on_type=AddsOnType.SERVICES.value,
        status=AddsOnStatus.PAID.value,
        refund_additional_services__isnull=True,
    ).select_related('segregation_type', 'requested_by')
