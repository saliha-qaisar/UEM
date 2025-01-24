from rest_framework import viewsets
from inventories.models import OrderLineItem
from inventories.serializers import OrderLineItemSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class OrderLineItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = OrderLineItem.objects.all()
    serializer_class = OrderLineItemSerializer
