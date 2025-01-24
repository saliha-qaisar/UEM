from rest_framework import viewsets
from inventories.models import Item
from inventories.serializers import ItemSerializer
from django_filters.rest_framework import DjangoFilterBackend
from inventories.filter_sets import ItemFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class ItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = ItemFilter
