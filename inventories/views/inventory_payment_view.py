from rest_framework import viewsets
from inventories.models import InventoryPayment
from inventories.serializers import InventoryPaymentSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class InventoryPaymentViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryPayment.objects.all()
    serializer_class = InventoryPaymentSerializer
