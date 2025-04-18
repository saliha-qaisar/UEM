from rest_framework import viewsets, status
from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from jobs.utils import get_job_or_404
from django.db import transaction
from rest_framework.decorators import action
from rest_framework.response import Response

from users.enums.user_actions import GeneralActions
from inventories.permissions import CanPayInventoryInvoice


class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer

    # def get_permissions(self):
    #     action = self.action or self.action_map.get(self.request.method.lower())

    #     if action == "pay_invoices_againt_job":
    #         return [IsAuthenticated(), CanPayInventoryInvoice()]

    #     return super().get_permissions()

    @action(detail=False, methods=["get"], url_path="get-invoices-against-job")
    def get_invoices_againt_job(self, request, pk=None):
        try:

            job_id = request.query_params.get("job_id", None)
            if job_id:
                job = get_job_or_404(int(job_id))

            invoice = InventoryInvoice.objects.filter(inventory_request__job=job)
            serializer = InventoryInvoiceSerializer(invoice, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["patch"], url_path="pay-invoice-against-job")
    def pay_invoices_againt_job(self, request, pk=None):
        try:
            with transaction.atomic():
                try:

                    invoice = self.get_object()
                    invoice.status = "Paid"
                    invoice.save()
                    invoice.inventory_request.status = "Paid"
                    invoice.inventory_request.save()
                    request_items = (
                        invoice.inventory_request.inventory_request_items.all()
                    )
                    for item in request_items:
                        item.status = "Paid"
                        item.save()
                    serializer = InventoryInvoiceSerializer(invoice)
                    return Response(serializer.data)
                except Exception as e:
                    transaction.set_rollback(True)
                    return Response(
                        {"error": str(e)}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
