from django.db import transaction
from django.db.models import Sum
from django.contrib.contenttypes.models import ContentType
from celery import shared_task
from celery.utils.log import get_task_logger

from jobs.utils import get_category_hierarchy
from jobs.enums import (
    RefundReason,
    RefundType,
    InvoiceType,
    RefundItemType,
    AddsOnType,
    AddsOnStatus,
    RefundStatus,
    RefundPaymentStatus,
)
from jobs.models import Refund, RefundItem, RefundItemInstance, Job
from jobs.models.media import Media
from inventories.utils import get_unused_inventory_of_job, get_used_inventory_of_job
from inventories.models import InventoryRequest, InventoryRequestItem

logger = get_task_logger(__name__)


def get_charge_id(invoice_qs, invoice_type=None):
    """
    Function to retrieve the charge ID from the first payment of an invoice.
    """
    if invoice_type:
        invoice_qs = invoice_qs.filter(invoice_type=invoice_type)
    invoice = invoice_qs.first()
    return (
        invoice.payments.first().charge_id
        if invoice and invoice.payments.exists()
        else None
    )


def get_job_data_for_refund(job):
    """
    Function to compile comprehensive job data required for refund processing.
    """

    category_hierarchy = get_category_hierarchy(job)
    used_inventory_items = get_used_inventory_of_job(job)
    unused_inventory_items = get_unused_inventory_of_job(job)

    service_refund_item = job.refund_items.filter(
        type=RefundItemType.SERVICE.value
    ).first()
    additional_hours = {}
    add_on_hour = job.add_on_services.filter(
        adds_on_type=AddsOnType.HOURS.value,
        status=AddsOnStatus.PAID.value,
    ).first()

    if add_on_hour:
        invoice = add_on_hour.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_HOURS.value
        ).first()

        refund_item = add_on_hour.refund_items.filter(
            type=RefundItemType.ADDITIONAL_HOURS.value
        ).first()
        additional_hours = {
            "job_adds_on_request": add_on_hour.id,
            "hours": add_on_hour.no_of_hours,
            "original_amount": (
                round(invoice.service_price * 1.15, 2) if invoice else 0.0
            ),
            "refund_amount": (
                round(refund_item.refund_amount, 2) if refund_item else 0.0
            ),
            "refund_status": add_on_hour.refund_status,
            "charge_id": (
                invoice.payments.first().charge_id
                if invoice and invoice.payments.exists()
                else None
            ),
        }

    additional_services = {}
    add_on_service = job.add_on_services.filter(
        adds_on_type=AddsOnType.SERVICES.value,
        status=AddsOnStatus.PAID.value,
    ).first()

    if add_on_service:
        invoice = add_on_service.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
        ).first()

        refund_item = add_on_service.refund_items.filter(
            type=RefundItemType.ADDITIONAL_SERVICE.value
        ).first()
        additional_services = {
            "job_adds_on_request": add_on_service.id,
            "category": (
                add_on_service.segregation_type.category.parent_category.name
                if add_on_service.segregation_type
                and add_on_service.segregation_type.category
                and add_on_service.segregation_type.category.parent_category
                else None
            ),
            "subcategory": (
                add_on_service.segregation_type.category.name
                if add_on_service.segregation_type
                and add_on_service.segregation_type.category
                else None
            ),
            "segregation_type_name": (
                add_on_service.segregation_type.name
                if add_on_service.segregation_type
                else None
            ),
            "original_amount": (
                round(invoice.service_price * 1.15, 2) if invoice else 0.0
            ),
            "refund_amount": (
                round(refund_item.refund_amount, 2) if refund_item else 0.0
            ),
            "refund_status": add_on_service.refund_status,
            "charge_id": (
                invoice.payments.first().charge_id
                if invoice and invoice.payments.exists()
                else None
            ),
        }

    job_info = {
        "job_id": job.id,
        "category": category_hierarchy[1] if category_hierarchy else None,
        "subcategory": (category_hierarchy[0] if len(category_hierarchy) > 1 else None),
        "job_category_type": job.job_category_type,
        "service": {
            "segregation_type_name": (
                job.segregation_type.name if job.segregation_type else None
            ),
            "original_amount": round(job.price * 1.15, 2) if job.price else 0.0,
            "refund_amount": (
                round(service_refund_item.refund_amount, 2)
                if service_refund_item
                else 0.0
            ),
            "refund_status": job.refund_status,
            "charge_id": get_charge_id(
                job.invoices, invoice_type=InvoiceType.SERVICE.value
            ),
        },
        "tax_percentage": 15.0,
        "status": job.status,
        "used_inventory_items": [
            {
                "item_assignment": item.id,
                "item_name": item.item_instance.batch.item.name,
                "item_barcode": item.item_instance.batch.item.barcode,
                "barcode": item.item_instance.batch.batch_number,
                "original_amount": (lambda price: price * 1.15)(
                    item.inventory_request.inventory_request_items.filter(
                        item=item.item_instance.batch.item
                    )
                    .first()
                    .sale_price
                ),
                "charge_id": get_charge_id(
                    item.inventory_request.inventory_invoice,
                    invoice_type=InvoiceType.INVENTORY.value,
                ),
                "inventory_request": item.inventory_request.id,
                "refund_amount": (
                    refund_item_instance.refund_amount
                    if (refund_item_instance := item.refund_item_instance.first())
                    else None
                ),
                "refund_status": item.refund_status,
            }
            for item in used_inventory_items
        ],
        "unused_inventory_items": [
            {
                "item_assignment": item.id,
                "item_name": item.item_instance.batch.item.name,
                "item_barcode": item.item_instance.batch.item.barcode,
                "barcode": item.item_instance.batch.batch_number,
                "original_amount": (lambda price: price * 1.15)(
                    item.inventory_request.inventory_request_items.filter(
                        item=item.item_instance.batch.item
                    )
                    .first()
                    .sale_price
                ),
                "charge_id": get_charge_id(
                    item.inventory_request.inventory_invoice,
                    invoice_type=InvoiceType.INVENTORY.value,
                ),
                "inventory_request": item.inventory_request.id,
                "refund_amount": (
                    refund_item_instance.refund_amount
                    if (refund_item_instance := item.refund_item_instance.first())
                    else None
                ),
                "refund_status": item.refund_status,
            }
            for item in unused_inventory_items
        ],
        "additional_hours": additional_hours,
        "additional_services": additional_services,
    }

    return job_info


def get_job_total_refund_amount(job):
    items_total = (
        RefundItem.objects.filter(
            refund__job=job, refund__status=RefundStatus.PROCESSED.value
        ).aggregate(total=Sum("refund_amount"))["total"]
        or 0
    )

    return round(items_total, 2)


def get_refund_total_refund_amount(refund):
    items_total = (
        RefundItem.objects.filter(refund=refund).aggregate(total=Sum("refund_amount"))[
            "total"
        ]
        or 0
    )

    return round(items_total, 2)


def get_media_urls_for_refund_item(refund_item):
    content_type = ContentType.objects.get_for_model(RefundItem)
    media_qs = Media.objects.filter(content_type=content_type, object_id=refund_item.id)
    return media_qs


@shared_task(
    bind=True,
    queue="job_refund",
    routing_key="job.refund.completion",
    name="job_completion_refund_task",
)
def job_completion_refund_task(self, job_id):
    """
    Task to automatically initiate refund for unused inventory items when a job is completed.
    """
    try:
        logger.info(
            f"Job ID: {job_id} - Initiating job completion refund for unused inventory items."
        )
        job = Job.objects.get(id=job_id)
        unused_inventory_items = get_unused_inventory_of_job(job)

        if not unused_inventory_items.exists():
            logger.info(
                f"Job ID: {job_id} - No unused inventory items found. Refund not required."
            )
            return f"Job ID: {job_id} - No unused inventory items found. Refund not required."

        already_refunded = RefundItemInstance.objects.filter(
            item_assignment__in=unused_inventory_items
        ).values_list("item_assignment_id", flat=True)

        items_to_refund = [
            item for item in unused_inventory_items if item.id not in already_refunded
        ]

        if not items_to_refund:
            logger.info(
                f"Job ID: {job_id} - Refund for all unused inventory items has already been initiate"
            )
            return f"Job ID: {job_id} - Refund for all unused inventory items has already been initiated."

        else:
            with transaction.atomic():
                refund = Refund.objects.create(
                    job=job,
                    reason=RefundReason.UNUSED_INVENTORY.value,
                    description="Automatic refund for unused inventory after job completion.",
                    type=RefundType.INVENTORY.value,
                )

                for item in items_to_refund:
                    logger.info(
                        f"Job ID: {job_id} - Initiating refund for unused inventory item id: {item.id}."
                    )

                    inventory_request = item.inventory_request
                    charge_id = get_charge_id(
                        inventory_request.inventory_invoice,
                        invoice_type=InvoiceType.INVENTORY.value,
                    )
                    refund_item, created = RefundItem.objects.get_or_create(
                        inventory_request=inventory_request,
                        refund=refund,
                        charge_id=charge_id,
                        type=RefundItemType.INVENTORY.value,
                        defaults={
                            "original_amount": 0.0,
                            "refund_amount": 0.0,
                        },
                    )
                    original_amount_without_tax = (
                        item.inventory_request.inventory_request_items.filter(
                            item=item.item_instance.batch.item
                        )
                        .first()
                        .sale_price
                    )
                    original_amount = (
                        original_amount_without_tax
                        + original_amount_without_tax * (15 / 100)
                    )
                    refund_amount = original_amount
                    barcode = item.item_instance.batch.batch_number
                    RefundItemInstance.objects.create(
                        refund_item=refund_item,
                        item_assignment=item,
                        original_amount=original_amount,
                        refund_amount=refund_amount,
                        barcode=barcode,
                    )
                    item.refund_status = RefundPaymentStatus.REFUND_INITIATED.value
                    item.save(update_fields=["refund_status"])
                    refund_item.refresh_from_db()
                    refund_item.refund_amount += refund_amount
                    refund_item.original_amount += original_amount
                    refund_item.save(update_fields=["refund_amount", "original_amount"])

            return "Task Finished"

    except Exception as e:
        logger.exception(
            f"job_completion_refund_task: Error while initiating refund for unused inventory items of job: {job_id}: {e}"
        )
        self.retry(exc=e, countdown=60)

        return "Error"


@shared_task(
    bind=True,
    queue="job_refund",
    routing_key="job.refund.cancellation",
    name="job_cancellation_refund_task",
)
def job_cancellation_refund_task(self, job_id):
    """
    Task to automatically initiate refund when a job is cancelled.
    """
    try:
        logger.info(f"Job ID: {job_id} - Initiating job cancellation refund.")
        job = Job.objects.get(id=job_id)

        if RefundItem.objects.filter(job=job).exists():
            logger.info(
                f"Job ID: {job_id} - Refund for service has already been initiated."
            )
            return f"Job ID: {job_id} - Refund for service has already been initiated."

        with transaction.atomic():
            refund = Refund.objects.create(
                job=job,
                reason=RefundReason.CANCELLED_JOB.value,
                description="Automatic refund for job after job cancellation.",
                type=RefundType.SERVICE.value,
            )
            original_amount_without_tax = round(job.price, 2)
            original_amount = (
                original_amount_without_tax + original_amount_without_tax * (15 / 100)
            )
            refund_amount = original_amount
            charge_id = get_charge_id(
                job.invoices, invoice_type=InvoiceType.SERVICE.value
            )

            RefundItem.objects.create(
                job=job,
                refund=refund,
                charge_id=charge_id,
                original_amount=original_amount,
                refund_amount=refund_amount,
                type=RefundType.SERVICE.value,
            )
            job.refund_status = RefundPaymentStatus.REFUND_INITIATED.value
            job.save(update_fields=["refund_status"])
            return "Task Finished"

    except Exception as e:
        logger.exception(
            f"job_cancellation_refund_task: Error while initiating refund for job: {job_id}: {e}"
        )
        self.retry(exc=e, countdown=60)

        return "Error"


@shared_task(
    bind=True,
    queue="job_refund",
    routing_key="job.refund.rejected.inventory",
    name="rejected_inventory_refund_task",
)
def rejected_inventory_refund_task(
    self, inventory_request_id, rejected_inventory, user_id
):
    """
    Task to automatically initiate refund for rejected paid inventory items.
    """
    try:

        logger.info(
            f"IR ID: {inventory_request_id} - Initiating rejected inventory refund for  inventory requests."
        )

        if (
            len(rejected_inventory) == 0
            or sum(item.get("quantity", 0) for item in rejected_inventory) < 0
        ):
            logger.info(
                f"IR ID: {inventory_request_id} - No  rejected inventory items found. Refund not required."
            )
            return f"IR ID: {inventory_request_id} - No  rejected inventory found. Refund not required."

        else:
            inventory_request = InventoryRequest.objects.filter(
                id=int(inventory_request_id)
            ).first()
            with transaction.atomic():
                refund = Refund.objects.create(
                    job=inventory_request.job,
                    reason=RefundReason.REJECTED_INVENTORY_REQUEST.value,
                    description="Automatic refund for rejected paid inventory.",
                    type=RefundType.INVENTORY.value,
                )

                for item in rejected_inventory:

                    inventory_request_item_id = item["inventory_request_item"]
                    inventory_request_item = InventoryRequestItem.objects.get(
                        id=inventory_request_item_id
                    )

                    logger.info(
                        f"IR ID: {inventory_request_id} - Initiating refund for rejected inventory item id: {inventory_request_item.item.id}."
                    )

                    charge_id = get_charge_id(
                        inventory_request.inventory_invoice,
                        invoice_type=InvoiceType.INVENTORY.value,
                    )
                    refund_item, created = RefundItem.objects.get_or_create(
                        inventory_request=inventory_request,
                        refund=refund,
                        charge_id=charge_id,
                        type=RefundItemType.INVENTORY.value,
                        defaults={
                            "original_amount": 0.0,
                            "refund_amount": 0.0,
                        },
                    )
                    original_amount_without_tax = item["total_price"]
                    original_amount = (
                        original_amount_without_tax
                        + original_amount_without_tax * (15 / 100)
                    )
                    refund_amount = original_amount

                    RefundItemInstance.objects.create(
                        refund_item=refund_item,
                        inventory_request_item=inventory_request_item,
                        original_amount=original_amount,
                        refund_amount=refund_amount,
                        quantity=item["quantity"],
                    )
                    refund_item.refresh_from_db()
                    refund_item.refund_amount += refund_amount
                    refund_item.original_amount += original_amount
                    refund_item.save(update_fields=["refund_amount", "original_amount"])

            return "Task Finished"

    except Exception as e:
        logger.exception(
            f"rejected_inventory_refund_task: Error while initiating refund for rejected inventory items of IR: {inventory_request_id}: {e}"
        )
        self.retry(exc=e, countdown=60)

        return "Error"
