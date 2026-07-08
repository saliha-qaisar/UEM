from rest_framework import viewsets
from inventories.models import Inventory
from inventories.serializers import InventorySerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules


@require_module_access(Modules.INVENTORY)
class InventoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Inventory.objects.all()
    serializer_class = InventorySerializer
