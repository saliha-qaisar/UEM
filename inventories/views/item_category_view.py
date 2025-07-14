from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import ItemCategory
from inventories.serializers import ItemCategorySerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ItemCategoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemCategory.objects.all()
    serializer_class = ItemCategorySerializer
