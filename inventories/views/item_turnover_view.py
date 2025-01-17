from rest_framework import viewsets
from inventories.models import ItemTurnover
from inventories.serializers import ItemTurnoverSerializer


class ItemTurnoverViewSet(viewsets.ModelViewSet):
    queryset = ItemTurnover.objects.all()
    serializer_class = ItemTurnoverSerializer
