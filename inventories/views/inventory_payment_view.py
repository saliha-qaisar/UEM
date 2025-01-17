from rest_framework import viewsets
from inventories.models import InventoryPayment
from inventories.serializers import InventoryPaymentSerializer


class InventoryPaymentViewSet(viewsets.ModelViewSet):
    queryset = InventoryPayment.objects.all()
    serializer_class = InventoryPaymentSerializer
