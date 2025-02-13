from rest_framework import viewsets
from inventories.models import ItemSubcategory
from inventories.serializers import ItemSubcategorySerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ItemSubcategoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemSubcategory.objects.all()
    serializer_class = ItemSubcategorySerializer
