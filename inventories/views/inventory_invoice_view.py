from django.db import transaction
import json
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response

from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer
from inventories.permissions import CanPayOrRejectInventoryInvoice
from inventories.enums import InventoryRequestStatus, PaymentStatus

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.enums.user_actions import GeneralActions
from users.pagination import CustomPagination
from users.utils import clean_error_message

from jobs.utils import get_job_or_404

from notifications.utils import push_notification_to_coordinators


class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer
    pagination_class = CustomPagination

    def get_permissions(self):
        action = self.action or self.action_map.get(self.request.method.lower())

        if action in ["pay_invoices_against_job", "reject_invoices_against_job"]:
            return [IsAuthenticated(), CanPayOrRejectInventoryInvoice()]

        return super().get_permissions()

    @action(
        detail=False, methods=["get"], url_path="get-invoices-against-purchase-order"
    )
    def get_invoices(self, request):
        try:
            purchase_order_id = request.query_params.get("purchase_order_id")
            invoices = InventoryInvoice.objects.filter(
                purchase_order__id=purchase_order_id
            )
            return Response(
                {"data": InventoryInvoiceSerializer(instance=invoices, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-invoices-against-job")
    def get_invoices_against_job(self, request, pk=None):
        try:

            job_id = request.query_params.get("job_id", None)
            if job_id:
                job = get_job_or_404(int(job_id))

            invoice = InventoryInvoice.objects.filter(
                inventory_request__job=job, status=PaymentStatus.PENDING.value
            )
            serializer = InventoryInvoiceSerializer(invoice, many=True)
            return Response(serializer.data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["patch"], url_path="pay-invoices-against-job")
    def pay_invoices_against_job(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    invoice_ids_json = request.data.get("invoice_ids", [])

                    if not invoice_ids_json:
                        raise Exception("Please provide a list of invoice IDs.")

                    invoice_ids = json.loads(invoice_ids_json)
                    if not invoice_ids or not isinstance(invoice_ids, list):
                        raise Exception("Please provide a list of invoice IDs.")

                    paid_invoices = []

                    invoices = (
                        self.queryset.filter(id__in=invoice_ids)
                        .select_related("inventory_request")
                        .prefetch_related("inventory_request__inventory_request_items")
                    )
                    found_ids = [inv.id for inv in invoices]
                    missing_ids = set(invoice_ids) - set(found_ids)
                    if missing_ids:
                        raise Exception(f"Some invoices not found: {list(missing_ids)}")

                    for invoice in invoices:
                        if invoice.status == PaymentStatus.PAID.value:
                            raise Exception(f"Invoice {invoice.id} already paid")
                        if invoice.status == PaymentStatus.CANCELLED.value:
                            raise Exception(
                                f"You have already rejected Invoice {invoice.id}. "
                            )
                        invoice.status = PaymentStatus.PAID.value
                        invoice.save_with_user(request.user)
                        invoice.inventory_request.status = (
                            InventoryRequestStatus.PENDING_ASSIGNMENT.value
                        )
                        invoice.inventory_request.save_with_user(request.user)
                        request_items = (
                            invoice.inventory_request.inventory_request_items.all()
                        )
                        for item in request_items:
                            item.status = (
                                InventoryRequestStatus.PENDING_ASSIGNMENT.value
                            )
                            item.save_with_user(request.user)

                        push_notification_to_coordinators(
                            title="Inventory Request Received",
                            message=f"Inventory request has been received for {invoice.inventory_request.job.id} - {invoice.inventory_request.job.segregation_type.category.name} job",
                            type="INVENTORY_REQUEST_RECEIVED",
                            data_id=invoice.inventory_request.id,
                        )

                        paid_invoices.append(InventoryInvoiceSerializer(invoice).data)

                    return Response(paid_invoices)
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["patch"], url_path="reject-invoices-against-job")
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

                    paid_invoices = []

                    invoices = (
                        self.queryset.filter(id__in=invoice_ids)
                        .select_related("inventory_request")
                        .prefetch_related("inventory_request__inventory_request_items")
                    )
                    found_ids = [inv.id for inv in invoices]
                    missing_ids = set(invoice_ids) - set(found_ids)
                    if missing_ids:
                        raise Exception(f"Some invoices not found: {list(missing_ids)}")

                    for invoice in invoices:
                        if invoice.status == PaymentStatus.PAID.value:
                            raise Exception(f"Invoice {invoice.id} already paid.")
                        if invoice.status == PaymentStatus.CANCELLED.value:
                            raise Exception(
                                f"You have already rejected Invoice {invoice.id}. "
                            )
                        invoice.status = PaymentStatus.CANCELLED.value
                        invoice.save_with_user(request.user)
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

                        paid_invoices.append(InventoryInvoiceSerializer(invoice).data)
                    return Response(paid_invoices)
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
