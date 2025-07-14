from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import ReturnOrder
from inventories.serializers import ReturnOrderSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ReturnOrderViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ReturnOrder.objects.all()
    serializer_class = ReturnOrderSerializer
