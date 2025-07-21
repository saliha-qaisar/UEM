# payments/views.py
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import action

from jobs.models import Invoice, Payment
from jobs.enums import PaymentStatus, InvoiceType
from rest_framework.permissions import AllowAny
from django.db import IntegrityError, transaction

from jobs.serializers import JobSerializer, BookingSerializer
from jobs.tasks.worker_assignment_task import worker_assignment_task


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
                    if invoice.invoice_type:
                        if invoice.invoice_type == InvoiceType.SERVICE.value:
                            print("worker_assignment_task")

                            def post_commit_actions():
                                worker_assignment_task.delay(job=job, booking=booking)

                            transaction.on_commit(post_commit_actions)

                        invoice.mark_as_paid()

                else:
                    invoice.mark_as_failed()

        except IntegrityError:
            pass

        return Response({"status": "received"}, status=200)
