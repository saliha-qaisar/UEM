from rest_framework import viewsets
from inventories.models import ItemCategory
from inventories.serializers import ItemCategorySerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class ItemCategoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemCategory.objects.all()
    serializer_class = ItemCategorySerializer
