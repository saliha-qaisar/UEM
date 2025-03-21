from rest_framework import viewsets
from inventories.models import PurchaseOrder
from inventories.serializers import PurchaseOrderSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views import CustomPagination


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = PurchaseOrder.objects.all()
    serializer_class = PurchaseOrderSerializer
    pagination_class = CustomPagination
