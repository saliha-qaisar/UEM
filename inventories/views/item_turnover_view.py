from rest_framework import viewsets
from inventories.models import ItemTurnover
from inventories.serializers import ItemTurnoverSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ItemTurnoverViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemTurnover.objects.all()
    serializer_class = ItemTurnoverSerializer
