# payments/views.py
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import action
import json
from inventories.enums.inventory_request_status import InventoryRequestStatus
from jobs.models import Invoice, Payment
from jobs.enums import PaymentStatus, InvoiceType, JobStatus
from rest_framework.permissions import AllowAny
from django.db import IntegrityError, transaction

from jobs.serializers import JobSerializer, BookingSerializer

from jobs.tasks.worker_assignment_task import worker_assignment_task
from notifications.utils.push_notification_utils import (
    push_notification_to_user,
    push_notification_to_coordinators,
)
from notifications.utils.silent_notification_utils import (
    send_silent_notification_to_user,
)


def pay_inventory_invoice(invoice_id):
    invoice = (
        Invoice.objects.filter(id=invoice_id)
        .select_related("inventory_request")
        .prefetch_related("inventory_request__inventory_request_items")
    ).first()

    invoice.status = PaymentStatus.SUCCESS.value
    invoice.save()
    invoice.inventory_request.status = InventoryRequestStatus.PENDING_ASSIGNMENT.value
    invoice.inventory_request.save()
    request_items = invoice.inventory_request.inventory_request_items.all()
    for item in request_items:
        item.status = InventoryRequestStatus.PENDING_ASSIGNMENT.value
        item.save()

    push_notification_to_coordinators(
        title="Inventory Request Received",
        message=f"Inventory request has been received for {invoice.inventory_request.job.id} - {invoice.inventory_request.job.segregation_type.category.name} job",
        type="INVENTORY_REQUEST_RECEIVED",
        data_id=invoice.inventory_request.id,
    )


class TapWebhookView(viewsets.ViewSet):

    @csrf_exempt
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def webhook(self, request, *args, **kwargs):

        data = request.data

        tap_status = data.get("status")
        charge_id = data.get("id")
        amount = float(data.get("amount", 0))

        invoice_id = data.get("metadata", {}).get("invoice_id")

        try:
            invoice = Invoice.objects.get(id=int(invoice_id))
        except Invoice.DoesNotExist:
            return Response({"error": "Invoice not found"}, status=404)

        try:
            with transaction.atomic():

                Payment.objects.create(
                    invoice=invoice,
                    amount=amount,
                    status=(
                        PaymentStatus.SUCCESS
                        if tap_status == "CAPTURED"
                        else PaymentStatus.FAILED
                    ),
                    charge_id=charge_id,
                    card_last4=data.get("card", {}).get("last_four"),
                    card_brand=data.get("card", {}).get("brand"),
                    gateway_response=data,
                    paid_at=now(),
                )
                job = JobSerializer(invoice.job).data
                booking = BookingSerializer(invoice.job.booking).data

                if tap_status == "CAPTURED":
                    if invoice.invoice_type == InvoiceType.SERVICE.value:
                        invoice.job.status = JobStatus.PENDING_SCHEDULING.value
                        invoice.job.save()
                        print("worker_assignment_task")

                        push_notification_to_coordinators(
                            title="Payment Successful",
                            message=f" Payment successful for job {job["id"]} -{invoice.job.segregation_type.category.name}.",
                            type="JOB_PAID",
                            data_id=job["id"],
                        )

                        def post_commit_actions():
                            worker_assignment_task.delay(job=job, booking=booking)

                        transaction.on_commit(post_commit_actions)
                    elif invoice.invoice_type == InvoiceType.INVENTORY.value:
                        pay_inventory_invoice(invoice_id)

                    try:

                        invoice.mark_as_paid()
                    except Exception as e:
                        print(e)

                else:
                    invoice.mark_as_failed()

        except IntegrityError:
            return Response(
                {"error": "Payment has already been made for the invoice"}, status=400
            )

        return Response({"status": "received"}, status=200)
