from rest_framework import viewsets
from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer
