from rest_framework import viewsets
from inventories.models import ItemCategory
from inventories.serializers import ItemCategorySerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules


@require_module_access(Modules.INVENTORY)
class ItemCategoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemCategory.objects.all()
    serializer_class = ItemCategorySerializer
