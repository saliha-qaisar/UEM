from rest_framework import viewsets
from inventories.models import InventoryDispute
from inventories.serializers import InventoryDisputeSerializer


class InventoryDisputeViewSet(viewsets.ModelViewSet):
    queryset = InventoryDispute.objects.all()
    serializer_class = InventoryDisputeSerializer
