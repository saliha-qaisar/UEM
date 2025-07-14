from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import InventoryPayment
from inventories.serializers import InventoryPaymentSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class InventoryPaymentViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryPayment.objects.all()
    serializer_class = InventoryPaymentSerializer
