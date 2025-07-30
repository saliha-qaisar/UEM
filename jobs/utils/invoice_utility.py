from celery import shared_task
from inventories.enums.inventory_request_status import InventoryRequestStatus
from jobs.enums import InvoiceStatus

from jobs.models import Invoice

from django.db import transaction


def reject_inventory_invoice(invoice_ids, request=None):
    from jobs.serializers import InventoryRequestInvoiceSerializer

    try:
        reject_invoices = []

        with transaction.atomic():

            invoices = (
                Invoice.objects.filter(id__in=invoice_ids)
                .select_related("inventory_request")
                .prefetch_related("inventory_request__inventory_request_items")
            )
            found_ids = [inv.id for inv in invoices]
            missing_ids = set(invoice_ids) - set(found_ids)
            if missing_ids:
                raise Exception(f"Some invoices not found: {list(missing_ids)}")

            for invoice in invoices:
                if invoice.status == InvoiceStatus.PAID.value:
                    raise Exception(f"Invoice {invoice.id} already paid.")
                if invoice.status == InvoiceStatus.CANCELLED.value:
                    raise Exception(f"You have already rejected Invoice {invoice.id}. ")
                invoice.status = InvoiceStatus.CANCELLED.value
                invoice.save()
                invoice.inventory_request.status = InventoryRequestStatus.REJECTED.value
                invoice.inventory_request.save()
                request_items = invoice.inventory_request.inventory_request_items.all()
                for item in request_items:
                    item.status = InventoryRequestStatus.REJECTED.value
                    item.save()

                reject_invoices.append(InventoryRequestInvoiceSerializer(invoice).data)
                return reject_invoices
    except Exception as e:
        raise e


# tasks.py
from django.utils.timezone import now


@shared_task(queue="nightly", routing_key="nightly.expire_old_invoices")
def expire_old_invoices():
    invoices = Invoice.objects.filter(status=InvoiceStatus.PENDING.value)
    print("Expire old invoices", invoices.count())
    for invoice in invoices:
        if invoice.is_expired():
            print("Expired", invoice.id)
            invoice.mark_expired()
