import json
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from rest_framework import status

from inventories.enums.inventory_request_status import InventoryRequestStatus
from jobs.enums import InvoiceStatus, InvoiceType
from jobs.utils.job_utility import get_job_or_404
from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from jobs.models import Invoice
from jobs.serializers import JobInvoiceSerializer, InventoryRequestInvoiceSerializer
from jobs.utils import initiate_payment, verify_payment
from users.utils.serializers_utility import clean_error_message


class InvoiceViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Invoice.objects.all().filter(invoice_type=InvoiceType.SERVICE.value)
    serializer_class = JobInvoiceSerializer

    #
    def _reject_inventory_invoice(self, invoice_ids, request):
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
                        raise Exception(
                            f"You have already rejected Invoice {invoice.id}. "
                        )
                    invoice.status = InvoiceStatus.CANCELLED.value
                    invoice.save()
                    invoice.inventory_request.status = (
                        InventoryRequestStatus.REJECTED.value
                    )
                    invoice.inventory_request.save_with_user(request.user)
                    request_items = (
                        invoice.inventory_request.inventory_request_items.all()
                    )
                    for item in request_items:
                        item.status = InventoryRequestStatus.REJECTED.value
                        item.save_with_user(request.user)

                    reject_invoices.append(
                        InventoryRequestInvoiceSerializer(invoice).data
                    )
                    return reject_invoices
        except Exception as e:
            raise e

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

    @action(detail=False, methods=["patch"], url_path="reject-invoices")
    def reject_invoices_against_job(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    invoice_ids_json = request.data.get("invoice_ids", [])

                    if not invoice_ids_json:
                        raise Exception("Please provide a list of invoice IDs.")

                    invoice_ids = json.loads(invoice_ids_json)
                    if not invoice_ids or not isinstance(invoice_ids, list):
                        raise Exception("Please provide a list of invoice IDs.")
                    invoices = Invoice.objects.filter(id__in=invoice_ids)

                    if invoices.count() != len(invoice_ids):
                        raise Exception("One or more invoice IDs are invalid.")

                    invoice_types = set(invoice.invoice_type for invoice in invoices)

                    if len(invoice_types) > 1:
                        raise Exception(
                            "All selected invoices must be of the same type."
                        )
                    result = None
                    if invoices[0].invoice_type == InvoiceType.INVENTORY.value:
                        result = self._reject_inventory_invoice(invoice_ids, request)

                    elif invoices[0].invoice_type == InvoiceType.JOB.value:
                        for invoice in invoices:
                            invoice.status = InvoiceStatus.CANCELLED.value
                            invoice.save()
                            result.append(JobInvoiceSerializer(invoice).data)

                    return Response(
                        {"details": "Invoices rejected successfully", "data": result},
                        status=status.HTTP_200_OK,
                    )

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(methods=["get"], detail=False, url_path="get-invoice-against-job")
    def get_invoice_against_job(self, request):
        try:

            job_id = request.query_params.get("job_id", None)
            if job_id:
                job = get_job_or_404(int(job_id))
            else:
                raise Exception("Please provide a valid job id.")

            invoice = Invoice.objects.filter(
                job=job,
                status=InvoiceStatus.PENDING.value,
                invoice_type=InvoiceType.SERVICE.value,
            ).first()
            serializer = JobInvoiceSerializer(invoice)
            return Response(serializer.data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        methods=["get"],
        detail=False,
        url_path="get-inventory_request_invoices_against_job",
    )
    def get_invoice_against_job(self, request):
        try:

            job_id = request.query_params.get("job_id", None)
            if job_id:
                job = get_job_or_404(int(job_id))
            else:
                raise Exception("Please provide a valid job id")

            invoice = Invoice.objects.filter(
                job=job,
                status=InvoiceStatus.PENDING.value,
                invoice_type=InvoiceType.INVENTORY.value,
            )
            serializer = InventoryRequestInvoiceSerializer(invoice, many=True)
            return Response(serializer.data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
