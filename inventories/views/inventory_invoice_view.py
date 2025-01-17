from rest_framework import viewsets
from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer


class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer
