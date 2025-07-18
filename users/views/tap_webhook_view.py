# payments/views.py
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import action

from jobs.models import Invoice, Payment
from jobs.enums import PaymentStatus
from rest_framework.permissions import AllowAny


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

        if not Payment.objects.filter(tap_charge_id=charge_id).exists():
            Payment.objects.create(
                invoice=invoice,
                amount=amount,
                status=(
                    PaymentStatus.SUCCESS
                    if tap_status == "CAPTURED"
                    else PaymentStatus.FAILED
                ),
                tap_charge_id=charge_id,
                card_last4=data.get("card", {}).get("last_four"),
                card_brand=data.get("card", {}).get("brand"),
                gateway_response=data,
                paid_at=now(),
            )
            if tap_status == "CAPTURED":
                invoice.mark_as_paid()

        return Response({"status": "received"}, status=200)
