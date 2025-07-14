from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import OrderLineItem
from inventories.serializers import OrderLineItemSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class OrderLineItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = OrderLineItem.objects.all()
    serializer_class = OrderLineItemSerializer
