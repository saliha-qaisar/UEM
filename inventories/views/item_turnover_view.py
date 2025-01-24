from rest_framework import viewsets
from inventories.models import ItemTurnover
from inventories.serializers import ItemTurnoverSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class ItemTurnoverViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemTurnover.objects.all()
    serializer_class = ItemTurnoverSerializer
