from datetime import date, datetime, timezone
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status

from jobs.enums.invoices_status import InvoiceStatus
from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from jobs.models import Invoice
from jobs.serializers import InvoiceSerializer
from jobs.utils import initiate_payment, verify_payment
from users.utils.serializers_utility import clean_error_message


class InvoiceViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer

    @action(methods=["patch"], detail=True, url_path="pay-invoice")
    def pay_invoice(self, request, pk=None):
        try:
            invoice = Invoice.objects.get(pk=pk)
            if invoice.is_expired():
                return Response(
                    {"error": "Invoice is expired."}, status=status.HTTP_400_BAD_REQUEST
                )
            elif invoice.is_paid():
                return Response(
                    {"error": "Invoice is already paid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            elif not invoice.is_valid_to_pay():
                return Response(
                    {"error": "Invoice is not valid to Pay."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            url = None

            if invoice.status != InvoiceStatus.FAILED.value and invoice.payment_url:
                url = invoice.payment_url
            else:
                url = initiate_payment(invoice)
                invoice.payment_url = url
                invoice.save()
            data = {"url": url}
            return Response(
                {"details": "Payment Initiated Successfully", "data": data},
                status=status.HTTP_201_CREATED,
            )
        except ObjectDoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(methods=["get"], detail=False, url_path="verify-payment")
    def verify_tap_payment(self, request):
        try:
            tap_id = request.query_params.get("tap_id")

            result = verify_payment(tap_id)

            return Response(
                {
                    "details": "Payment Verified Successfully",
                    "data": {"status": result},
                },
                status=status.HTTP_200_OK,
            )

        except ObjectDoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
