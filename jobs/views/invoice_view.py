import json
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.filters import SearchFilter

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend


from jobs.enums import InvoiceStatus, InvoiceType
from jobs.enums.job_status import JobStatus
from jobs.enums.subscription_status import SubscriptionStatus
from jobs.models.subscription import Subscription
from jobs.utils import get_job_or_404, initiate_payment, verify_payment
from jobs.models import Invoice
from jobs.serializers import (
    JobInvoiceSerializer,
    InventoryRequestInvoiceSerializer,
    JobsAddsOnInvoiceSerializer,
    SubscriptionInvoiceSerializer,
)
from jobs.filter_sets import InvoiceFilter

from jobs.permissions import CanPayOrRejectInvoice
from jobs.enums import AddsOnStatus

from users.utils.serializers_utility import clean_error_message
from users.pagination import CustomPagination
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class InvoiceViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Invoice.objects.all().filter(
        invoice_type=InvoiceType.SERVICE.value,
        status__in=[InvoiceStatus.PAID.value, InvoiceStatus.REFUNDED.value],
    )
    serializer_class = JobInvoiceSerializer
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_class = InvoiceFilter
    search_fields = ["job__id", "subscription__id"]

    def get_permissions(self):
        action = self.action or self.action_map.get(self.request.method.lower())

        if action in ["pay_invoice", "reject_invoices_against_job"]:
            return [IsAuthenticated(), CanPayOrRejectInvoice()]

        return super().get_permissions()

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
                invoice.status = InvoiceStatus.PENDING.value
                invoice.save()
            else:
                url = initiate_payment(invoice)
                invoice.payment_url = url
                invoice.status = InvoiceStatus.PENDING.value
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
                    from jobs.utils.invoice_utility import reject_inventory_invoice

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
                    result = []
                    if invoices[0].invoice_type == InvoiceType.INVENTORY.value:

                        result = reject_inventory_invoice(invoice_ids, request)

                    elif (
                        invoices[0].invoice_type == InvoiceType.ADDITIONAL_SERVICE.value
                        or invoices[0].invoice_type
                        == InvoiceType.ADDITIONAL_HOURS.value
                    ):
                        for invoice in invoices:
                            invoice.status = InvoiceStatus.CANCELLED.value
                            invoice.save()
                            invoice.add_on_request.status = AddsOnStatus.CANCELLED.value
                            invoice.add_on_request.save()
                            result.append(JobsAddsOnInvoiceSerializer(invoice).data)
                    else:
                        for invoice in invoices:
                            invoice.status = InvoiceStatus.CANCELLED.value
                            invoice.save()
                            invoice.job.status = JobStatus.CANCELLED.value
                            invoice.job.save()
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
                status__in=[InvoiceStatus.PAID.value, InvoiceStatus.REFUNDED.value],
                invoice_type=InvoiceType.SERVICE.value,
            ).first()
            if invoice:

                serializer = JobInvoiceSerializer(invoice)
                return Response(serializer.data)

            else:
                raise Exception("No Paid invoice found against the job")
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        methods=["get"],
        detail=False,
        url_path="get-inventory_request_invoices_against_job",
    )
    def get_inventory_request_invoice_against_job(self, request):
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

    @action(
        methods=["get"],
        detail=False,
        url_path="get-subscription-invoices",
    )
    def get_subscription_invoices(self, request):
        try:

            sub_id = request.query_params.get("sub_id", None)
            package_id = request.query_params.get("package_id")
            search = request.query_params.get("search")

            if sub_id:
                subscription = Subscription.objects.get(id=int(sub_id))

                status_filter = (
                    [InvoiceStatus.PAID.value]
                    if subscription.status
                    in [
                        SubscriptionStatus.ACTIVE.value,
                        SubscriptionStatus.INACTIVE.value,
                    ]
                    else [InvoiceStatus.PENDING.value]
                )

                invoices = Invoice.objects.filter(
                    subscription=subscription,
                    status__in=status_filter,
                    invoice_type=InvoiceType.SUBSCRIPTION.value,
                )
            invoices = Invoice.objects.filter(
                status=InvoiceStatus.PAID.value,
                invoice_type=InvoiceType.SUBSCRIPTION.value,
            )
            if package_id:
                invoices = invoices.filter(subscription__package_id=int(package_id))

            if search:
                invoices = invoices.filter(
                    Q(subscription__package__name__icontains=search)
                    | Q(subscription__package__plan_type__icontains=search)
                    | Q(subscription__client__first_name__icontains=search)
                )

            page = self.paginate_queryset(invoices)
            if page is not None:
                serializer = SubscriptionInvoiceSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = SubscriptionInvoiceSerializer(invoices, many=True)
            return Response(serializer.data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
