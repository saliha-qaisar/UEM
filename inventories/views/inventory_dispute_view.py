from rest_framework import viewsets
from inventories.models import InventoryDispute
from inventories.serializers import InventoryDisputeSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class InventoryDisputeViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryDispute.objects.all()
    serializer_class = InventoryDisputeSerializer
