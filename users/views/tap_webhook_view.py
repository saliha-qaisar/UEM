# payments/views.py
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import action

from inventories.enums.inventory_request_status import InventoryRequestStatus
from jobs.enums import JobType, JobStatus
from jobs.models import Invoice, Payment
from jobs.enums import (
    PaymentStatus,
    InvoiceType,
    JobStatus,
    AddsOnStatus,
    JobCategoryType,
)
from rest_framework.permissions import AllowAny
from django.db import IntegrityError, transaction

from jobs.models.job import Job
from jobs.serializers import JobSerializer, BookingSerializer

from jobs.tasks.worker_assignment_task import worker_assignment_task
from notifications.utils.push_notification_utils import (
    push_notification_to_user,
    push_notification_to_coordinators,
)
from notifications.utils.silent_notification_utils import (
    send_silent_notification_to_user,
)
from users.utils.serializers_utility import clean_error_message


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


def append_adds_on_Services(job, add_on_request):
    try:
        data = {}
        segregation_type = add_on_request.segregation_type.all().first()
        no_of_hours = None
        no_of_employees = None
        if segregation_type.job_type == JobType.HOURLY.value:
            no_of_hours = add_on_request.no_of_hours
            no_of_employees = add_on_request.no_of_emplyees

        data = {
            "status": JobStatus.IN_PROGRESS.value,
            "price": add_on_request.total_amount,
            "segregation_type": segregation_type.id,
            "no_of_hours": no_of_hours,
            "no_of_employees": no_of_employees,
            "longtitude": job.longitude,
            "latitude": job.latitude,
            "address": job.address,
            "job_category": JobCategoryType.ADDITIONAL_SERVICE.value,
        }
        job_serializer = JobSerializer(data)

        return job_serializer.data
    except Exception as e:
        err_message = clean_error_message(str(e))
        return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)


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
                    elif invoice.invoice_type == InvoiceType.ADDITIONAL_HOURS.value:
                        invoice.job.additional_adds_on_hours = (
                            invoice.job.add_on_services.all().first().no_of_hours
                        )
                        booking = invoice.job.booking
                        if booking:
                            booking.estimated_completed_hours += (
                                invoice.job.additional_adds_on_hours
                            )
                            booking.save()
                        invoice.job.save()
                        invoice.job.add_on_services.all().update(
                            status=AddsOnStatus.PAID.value
                        )
                    elif invoice.invoice_type == InvoiceType.ADDITIONAL_SERVICE.value:
                        invoice.job.add_on_services.all().update(
                            status=AddsOnStatus.PAID.value
                        )
                        booking = invoice.job.booking
                        if booking:
                            booking.estimated_completed_hours += (
                                invoice.add_on_request.no_of_hours
                                if invoice.add_on_request.segregation_type.job_type
                                == JobType.HOURLY.value
                                else invoice.add_on_request.all()
                                .first()
                                .segregation_type.no_of_hours
                            )
                            booking.save()
                        invoice.job.save()
                        append_adds_on_Services(
                            invoice.job, invoice.job.add_on_services.all().first()
                        )
                    invoice.mark_as_paid()
                else:
                    invoice.mark_as_failed()

        except IntegrityError:
            return Response(
                {"error": "Payment has already been made for the invoice"}, status=400
            )
        # except Exception as e:
        #     err_message = clean_error_message(str(e))
        #     return Response({"error": err_message}, status=400)

        return Response({"status": "received"}, status=200)
