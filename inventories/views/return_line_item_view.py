from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import ReturnLineItem
from inventories.serializers import ReturnLineItemSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ReturnLineItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ReturnLineItem.objects.all()
    serializer_class = ReturnLineItemSerializer
