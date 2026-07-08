# payments/views.py
from datetime import datetime, timedelta
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from django.db import IntegrityError, transaction

from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
import logging

from jobs.enums.subscription_status import SubscriptionStatus
from notifications.utils.push_real_time_notifications_utils import (
    push_real_time_notification_to_user,
)

from notifications.utils.silent_notification_utils import (
    send_silent_notification_to_user,
)

logger = logging.getLogger(__name__)


from jobs.enums import JobType, JobStatus
from jobs.models import Invoice, Payment, JobEmployee, Job
from jobs.enums import (
    PaymentStatus,
    InvoiceType,
    JobStatus,
    AddsOnStatus,
    JobCategoryType,
)
from jobs.utils import get_job_hours
from jobs.serializers import JobSerializer, BookingSerializer
from jobs.tasks.worker_assignment_task import (
    worker_assignment_task,
    update_or_remove_employee_slots,
)

from notifications.utils.push_notification_utils import (
    push_notification_to_coordinators,
    push_notification_to_user,
)

from users.utils.serializers_utility import clean_error_message

from inventories.enums.inventory_request_status import InventoryRequestStatus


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


def cancel_employees_future_jobs_in_time_range(job, hours, employees):

    for emp in employees:
        job_start_date_time = datetime.combine(job.booking.date, job.booking.start_time)
        time_from = job_start_date_time + timedelta(
            hours=int(job.booking.estimated_completed_hours)
        )
        time_to = time_from + timedelta(hours=hours)

        logger.info("Cancellation job window, time_from : %s", time_from)
        logger.info("Cancellation job window, time_to : %s", time_to)

        overlapping_jobs = (
            Job.objects.filter(
                employees__id=emp.id,
                booking__start_time__gte=time_from,
                booking__start_time__lte=time_to,
            )
            .distinct()
            .exclude(id=job.id)
        )

        if overlapping_jobs.exists():
            overlapping_job_ids = overlapping_jobs.values_list("id", flat=True)

            JobEmployee.objects.filter(
                job_id__in=overlapping_job_ids, employee=emp
            ).update(status=JobStatus.CANCELLED.value)

            for overlapping_job in overlapping_jobs:
                overlapping_job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                overlapping_job.save(update_fields=["status"])

                logger.info("Escalated job: %s", overlapping_job.id)

                push_notification_to_coordinators(
                    title="Job Escalated",
                    message=(
                        f"{emp.first_name} {emp.last_name} cancelled the job. "
                        f"Assign worker manually to Job #{overlapping_job.id} - "
                        f"{overlapping_job.segregation_type.category.name}."
                    ),
                    type="JOB_ESCALATED",
                    data_id=overlapping_job.id,
                )


def pop_out_slots_of_employees(job, segregation, employees, no_of_hours):

    job_start_date_time = datetime.combine(job.booking.date, job.booking.start_time)
    time_from = job_start_date_time + timedelta(
        hours=int(job.booking.estimated_completed_hours)
    )
    logger.info("Pop out slot job window, time from: %s ", time_from)

    for emp in employees:
        update_or_remove_employee_slots(
            job, emp, 1, start_time=time_from.time(), number_of_hours=no_of_hours
        )


def append_adds_on_Services(job, add_on_request):
    data = {}
    segregation_type = add_on_request.segregation_type
    no_of_hours = None
    no_of_employees = None
    if segregation_type.job_type == JobType.HOURLY.value:
        no_of_hours = add_on_request.no_of_hours
        no_of_employees = add_on_request.no_of_employees

    data = {
        "status": JobStatus.IN_PROGRESS.value,
        "price": add_on_request.total_price,
        "segregation_type": segregation_type.id,
        "no_of_hours": no_of_hours,
        "no_of_employees": no_of_employees,
        "longtitude": job.longitude,
        "latitude": job.latitude,
        "address": job.address,
        "job_category_type": JobCategoryType.ADDITIONAL_SERVICE.value,
        "client": job.client.id,
    }
    job_serializer = JobSerializer(data=data)
    if job_serializer.is_valid():

        instance = job_serializer.save()
        job.add_on_service_job = instance
        job.save()
    else:

        raise Exception(job_serializer.errors)
    hours = (
        segregation_type.no_of_hours
        if segregation_type.job_type == JobType.FIXED.value
        else add_on_request.no_of_hours
    )
    employees = job.employees.all()

    cancel_employees_future_jobs_in_time_range(job, hours, employees)
    pop_out_slots_of_employees(job, segregation_type, employees, hours)

    return job_serializer.data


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
                job = JobSerializer(invoice.job).data if invoice.job else None
                booking = (
                    BookingSerializer(invoice.job.booking).data if invoice.job else None
                )

                if tap_status == "CAPTURED":
                    if invoice.invoice_type == InvoiceType.SERVICE.value:
                        invoice.job.status = JobStatus.PENDING_SCHEDULING.value
                        invoice.job.save()
                        real_time_title = None
                        real_time_body = None

                        push_notification_to_coordinators(
                            title="Payment Successful",
                            message=f" Payment successful for job {job["id"]} -{invoice.job.segregation_type.category.name}.",
                            type="JOB_PAID",
                            data_id=job["id"],
                        )
                        push_notification_to_user(
                            user=(
                                invoice.job.client
                                if invoice.job
                                else invoice.subscription.client
                            ),
                            title="Payment Successful",
                            message=f" Payment successful for job {job["id"]} -{invoice.job.segregation_type.category.name}.",
                            type="JOB_PAID",
                            data_id=job["id"],
                        )
                        real_time_title = "Payment Successful"
                        real_time_body = f" Payment successful for job {job['id']} -{invoice.job.segregation_type.category.name}."

                        def post_commit_actions():
                            worker_assignment_task.delay(job=job, booking=booking)

                        transaction.on_commit(post_commit_actions)
                    elif invoice.invoice_type == InvoiceType.INVENTORY.value:
                        pay_inventory_invoice(invoice_id)
                        push_notification_to_coordinators(
                            title="Inventory Payment Confirmed",
                            message=f"Inventory payment confirmed for {job['id']} - {invoice.job.segregation_type.category.name}.",
                            type="INVENTORY_REQUEST_PAID",
                            data_id=invoice.inventory_request.id,
                        )
                        real_time_title = "Inventory Payment Confirmed"
                        real_time_body = f"Inventory payment confirmed for {job['id']} - {invoice.job.segregation_type.category.name}."
                    elif invoice.invoice_type == InvoiceType.ADDITIONAL_HOURS.value:
                        invoice.job.additional_adds_on_hours = (
                            invoice.add_on_request.no_of_hours
                        )
                        booking = invoice.job.booking
                        invoice.job.save()

                        add_on_request = invoice.add_on_request
                        add_on_request.status = AddsOnStatus.PAID.value
                        add_on_request.save()
                        cancel_employees_future_jobs_in_time_range(
                            invoice.job,
                            invoice.add_on_request.no_of_hours,
                            invoice.job.employees.all(),
                        )
                        pop_out_slots_of_employees(
                            invoice.job,
                            invoice.job.segregation_type,
                            invoice.job.employees.all(),
                            invoice.add_on_request.no_of_hours,
                        )
                        if booking:
                            booking.estimated_completed_hours += (
                                invoice.add_on_request.no_of_hours
                            )
                            booking.save()
                        push_notification_to_coordinators(
                            title="Additional Hours Payment Confirmed",
                            message=f"Additional Hours payment confirmed for Job  {job['id']} - {invoice.job.segregation_type.category.name}.",
                            type="ADDITIONAL_HOURS_PAID",
                            data_id=job["id"],
                        )

                        real_time_title = "Additional Hours Payment Confirmed"
                        real_time_body = f"Additional Hours payment confirmed for Job  {job['id']} - {invoice.job.segregation_type.category.name}."

                    elif invoice.invoice_type == InvoiceType.ADDITIONAL_SERVICE.value:

                        add_on_request = invoice.add_on_request
                        add_on_request.status = AddsOnStatus.PAID.value
                        add_on_request.save()
                        booking = invoice.job.booking

                        invoice.job.save()
                        append_adds_on_Services(invoice.job, invoice.add_on_request)
                        if booking:
                            booking.estimated_completed_hours += (
                                invoice.add_on_request.no_of_hours
                                if invoice.add_on_request.segregation_type.job_type
                                == JobType.HOURLY.value
                                else invoice.add_on_request.segregation_type.no_of_hours
                            )
                            booking.save()
                        push_notification_to_coordinators(
                            title="Additional Service Payment Confirmed",
                            message=f"Additional service payment confirmed for Job {job['id']} - {invoice.job.segregation_type.category.name}.",
                            type="ADDITIONAL_SERVICE_PAID",
                            data_id=job["id"],
                        )
                        real_time_title = "Additional Service Payment Confirmed"
                        real_time_body = f"Additional service payment confirmed for Job {job['id']} - {invoice.job.segregation_type.category.name}."
                    else:
                        invoice.subscription.status = SubscriptionStatus.ACTIVE.value
                        invoice.subscription.save()

                        from jobs.utils.subscription_utility import (
                            schedule_visit_for_subscription,
                        )

                        schedule_visit_for_subscription(
                            invoice.subscription,
                            invoice.subscription.next_visit_schedule,
                        )
                        push_notification_to_coordinators(
                            title="Payment Successful",
                            message=f" Payment successful for Subscription {invoice.subscription.id} -{invoice.subscription.package.name}.",
                            type="SUBSCRIPTION_PAID",
                            data_id=invoice.subscription.id,
                        )
                        real_time_title = "Payment Successful"
                        real_time_body = f" Payment successful for Subscription {invoice.subscription.id} -{invoice.subscription.package.name}."
                    payload = {
                        "data_id": (
                            str(invoice.job.id)
                            if invoice.job
                            else str(invoice.subscription.id)
                        ),
                        "type": "job_update" if invoice.job else "subscription_update",
                    }
                    if invoice.job:

                        for emp in invoice.job.employees.all():
                            payload["worker_id"] = str(emp.id)
                            send_silent_notification_to_user(emp, payload)
                            push_real_time_notification_to_user(
                                user=emp,
                                title=real_time_title,
                                body=real_time_body,
                                type="JOB_PAID",
                                data_id=job["id"],
                            )
                    payload["client_id"] = (
                        str(invoice.job.client.id)
                        if invoice.job
                        else str(invoice.subscription.client.id)
                    )

                    send_silent_notification_to_user(
                        (
                            invoice.job.client
                            if invoice.job
                            else invoice.subscription.client
                        ),
                        payload,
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
