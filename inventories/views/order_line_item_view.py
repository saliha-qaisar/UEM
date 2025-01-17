from rest_framework import viewsets
from inventories.models import OrderLineItem
from inventories.serializers import OrderLineItemSerializer


class OrderLineItemViewSet(viewsets.ModelViewSet):
    queryset = OrderLineItem.objects.all()
    serializer_class = OrderLineItemSerializer
