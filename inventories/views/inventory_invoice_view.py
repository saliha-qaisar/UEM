from rest_framework import viewsets, status
from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from jobs.utils import get_job_or_404
from django.db import transaction
from rest_framework.decorators import action
from rest_framework.response import Response


class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer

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
