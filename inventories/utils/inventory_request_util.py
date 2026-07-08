from django.core.exceptions import ValidationError

from inventories.enums import DeliveryMode, InventoryRequestStatus, ItemAssignmentStatus
from django.db.models import Sum, Q

from jobs.enums.invoice_type import InvoiceType
from jobs.enums.invoices_status import InvoiceStatus

#


def validate_inventory_post_data(data: dict):
    error_messages = []

    inventory_request_id = data.get("inventory_request")
    alloted_items = data.get("allocated_item", [])
    delivery_worker = data.get("delivery_worker")

    if not inventory_request_id:
        error_messages.append("Inventory Request is required.")
    else:
        try:
            from inventories.models.inventory_request import InventoryRequest

            inventory_request = InventoryRequest.objects.get(id=inventory_request_id)
        except InventoryRequest.DoesNotExist:
            error_messages.append("Inventory request not found.")
        else:
            # 2. If delivery mode is DELIVERY, delivery_worker is required
            if alloted_items != [] and (
                inventory_request.delivery_mode == DeliveryMode.DELIVERY.value
                and not delivery_worker
            ):
                error_messages.append(
                    "Delivery Supervisor is required when delivery_mode is 'DELIVERY'."
                )
            elif delivery_worker:
                from users.models import Employee

                try:
                    Employee.objects.get(id=delivery_worker)
                except Employee.DoesNotExist:
                    error_messages.append("Delivery Supervisor not found.")

    for idx, item in enumerate(alloted_items):
        if "item" not in item:
            error_messages.append(f"allocated_item[{idx}].item: Item is required.")

        barcodes = item.get("barcodes", [])
        if not isinstance(barcodes, list) or not barcodes:
            error_messages.append(
                f"allocated_item[{idx}].barcodes: Barcodes must be a non-empty list."
            )
        else:
            for b_idx, barcode_entry in enumerate(barcodes):
                barcode = barcode_entry.get("barcode")
                quantity = barcode_entry.get("quantity")

                if not barcode:
                    error_messages.append(
                        f"allocated_item[{idx}].barcodes[{b_idx}].barcode: Barcode is required."
                    )

                if quantity is None:
                    error_messages.append(
                        f"allocated_item[{idx}].barcodes[{b_idx}].quantity: Quantity is required."
                    )
                else:
                    try:
                        quantity = int(quantity)
                        if quantity <= 0:
                            error_messages.append(
                                f"allocated_item[{idx}].barcodes[{b_idx}].quantity: Quantity must be a positive integer."
                            )
                    except (TypeError, ValueError):
                        error_messages.append(
                            f"allocated_item[{idx}].barcodes[{b_idx}].quantity: Quantity must be an integer."
                        )

    if error_messages:
        raise ValidationError("\n".join(error_messages))


def get_assigned_inventory_of_job(job, employee_id=None):

    from inventories.models.item_assignment import ItemAssignment

    if employee_id:
        item_assignments = ItemAssignment.objects.filter(
            inventory_request__job=job,
            status__in=[
                ItemAssignmentStatus.ASSIGNED.value,
            ],
            inventory_request__employee__id=employee_id,
        )
        return item_assignments
    else:
        item_assignments = ItemAssignment.objects.filter(
            inventory_request__job=job,
            status__in=[
                ItemAssignmentStatus.ASSIGNED.value,
            ],
        )
        return item_assignments


def get_used_inventory_of_job(job):

    from inventories.models.item_assignment import ItemAssignment

    item_assignments = ItemAssignment.objects.filter(
        inventory_request__job=job,
        status__in=[
            ItemAssignmentStatus.USED.value,
        ],
    )
    return item_assignments


def get_unused_inventory_of_job(job):

    from inventories.models.item_assignment import ItemAssignment

    item_assignments = ItemAssignment.objects.filter(
        inventory_request__job=job,
        status__in=[
            ItemAssignmentStatus.UNUSED.value,
            ItemAssignmentStatus.REQUESTED_RETURNED.value,
            ItemAssignmentStatus.RETURNED.value,
            ItemAssignmentStatus.LOST.value,
            ItemAssignmentStatus.DAMAGED.value,
        ],
    )
    return item_assignments


def get_pending_payment_inventory_of_job(job):
    from inventories.models.inventory_request import InventoryRequest

    pending_payment_items = []

    inventory_requests_pending_payment = InventoryRequest.objects.filter(
        job=job,
        status__in=[
            InventoryRequestStatus.PENDING_PAYMENT.value,
        ],
    )
    for inventory_request_item_pending_payment in inventory_requests_pending_payment:
        inventory_request_items = (
            inventory_request_item_pending_payment.inventory_request_items.all()
        )
        for inventory_request_item in inventory_request_items:
            if (
                inventory_request_item.status
                == InventoryRequestStatus.PENDING_PAYMENT.value
            ):
                pending_payment_items.append(inventory_request_item)
    return pending_payment_items


def get_pending_assignment_inventory_of_job(job):

    from inventories.models import InventoryRequestItem
    from inventories.enums import (
        InventoryRequestStatus,
        DeliveryMode,
    )

    return (
        InventoryRequestItem.objects.filter(inventory_request__job=job)
        .filter(
            Q(status=InventoryRequestStatus.PENDING_ASSIGNMENT.value)
            | Q(
                status=InventoryRequestStatus.ASSIGNED_DELIVERY.value,
                inventory_request__delivery_mode=DeliveryMode.DELIVERY.value,
            )
        )
        .select_related("inventory_request")
    )


def get_paid_inventory_request_of_job(job):

    from inventories.enums import (
        InventoryRequestStatus,
    )
    from jobs.enums import InvoiceStatus

    paid_inventory = job.inventory_requests.filter(
        status__in=[
            InventoryRequestStatus.ASSIGNED_DELIVERY,
            InventoryRequestStatus.ASSIGNED_WORKER,
            InventoryRequestStatus.PENDING_ASSIGNMENT,
            InventoryRequestStatus.RETURNED,
        ]
    ).distinct()

    paid_but_rejected_inventory = job.inventory_requests.filter(
        status__in=[
            InventoryRequestStatus.REJECTED,
        ],
        inventory_invoice__status=InvoiceStatus.PAID.value,
    ).distinct()

    return paid_inventory | paid_but_rejected_inventory


def get_inventory_price_against_a_job(job):
    from inventories.models.inventory_request import InventoryRequest

    # from inventories.models.inventory_invoice import InventoryInvoice
    from jobs.models.invoice import Invoice

    inventory_requests = InventoryRequest.objects.filter(job=job).exclude(
        status=InventoryRequestStatus.PENDING_PAYMENT.value
    )

    invoices = Invoice.objects.filter(
        inventory_request__in=inventory_requests,
        invoice_type=InvoiceType.INVENTORY.value,
        status__in=[
            InvoiceStatus.PAID.value,
            InvoiceStatus.PARTIALLY_PAID.value,
            InvoiceStatus.COMPLETED.value,
        ],
    )
    total_price = invoices.aggregate(total=Sum("service_price"))["total"] or 0
    return total_price


def check_item_instance_assigned_to_worker_and_job(item_instance, job, employee):
    from inventories.models.item_assignment import ItemAssignment
    from inventories.models.inventory_request import InventoryRequest

    inventory_requests = InventoryRequest.objects.filter(job=job, employee=employee)

    item_assignment = ItemAssignment.objects.filter(
        inventory_request__in=inventory_requests,
        item_instance=item_instance,
        status__in=[
            ItemAssignmentStatus.ASSIGNED_TO_DELIVERY.value,
            ItemAssignmentStatus.ASSIGNED.value,
        ],
    )
    if item_assignment.exists():
        return True
    else:
        return False


def get_item_instance_assigned_to_worker_and_job(job, employees):
    from inventories.models.item_assignment import ItemAssignment
    from inventories.models.inventory_request import InventoryRequest

    inventory_requests = InventoryRequest.objects.filter(
        job=job, employee__in=employees
    )

    item_assignment = ItemAssignment.objects.filter(
        inventory_request__in=inventory_requests,
        status__in=[
            ItemAssignmentStatus.ASSIGNED_TO_DELIVERY.value,
            ItemAssignmentStatus.ASSIGNED.value,
        ],
    )
    return item_assignment


def get_active_inventory_requests_of_job(job):
    from inventories.models.inventory_request import InventoryRequest

    inventory_requests = InventoryRequest.objects.filter(job=job).exclude(
        status__in=[
            InventoryRequestStatus.REJECTED.value,
            InventoryRequestStatus.RETURNED.value,
        ]
    )
    return inventory_requests
