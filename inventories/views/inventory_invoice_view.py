from django.db import transaction
import json
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response

from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer
from inventories.enums import PaymentStatus

from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from users.decorators.module_access_decorators import require_module_access
from users.pagination import CustomPagination
from users.permissions.user_permission import Modules
from users.utils import clean_error_message

from jobs.utils import get_job_or_404


@require_module_access(Modules.INVENTORY)
class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer
    pagination_class = CustomPagination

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
