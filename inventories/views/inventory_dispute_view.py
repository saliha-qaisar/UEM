from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import InventoryDispute
from inventories.serializers import InventoryDisputeSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class InventoryDisputeViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryDispute.objects.all()
    serializer_class = InventoryDisputeSerializer
