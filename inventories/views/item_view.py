from rest_framework import viewsets
from inventories.models import Item
from inventories.serializers import ItemSerializer
from django_filters.rest_framework import DjangoFilterBackend
from inventories.filter_sets import ItemFilter


class ItemViewSet(viewsets.ModelViewSet):
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = ItemFilter
