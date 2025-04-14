from rest_framework import viewsets
from inventories.models import PurchaseOrder
from inventories.serializers import PurchaseOrderSerializer
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views import CustomPagination
from rest_framework.filters import SearchFilter
from inventories.filter_sets import PurchaseOrderFilter
from rest_framework.decorators import action


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = PurchaseOrder.objects.all()
    serializer_class = PurchaseOrderSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = PurchaseOrderFilter
    search_fields = [
        "order_number",
        "vendor__company_name",
        "line_items__item__name",
        "line_items__ordered_quantity",
        "order_date",
        "expected_delivery_date",
        "status",
    ]
    pagination_class = CustomPagination
