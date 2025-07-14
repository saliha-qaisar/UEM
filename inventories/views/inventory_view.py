from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import Inventory
from inventories.serializers import InventorySerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class InventoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Inventory.objects.all()
    serializer_class = InventorySerializer
