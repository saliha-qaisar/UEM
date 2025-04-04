from rest_framework import viewsets
from inventories.models import Item
from inventories.serializers import ItemSerializer
from django_filters.rest_framework import DjangoFilterBackend
from inventories.filter_sets import ItemFilter
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views.employee_view import CustomPagination
from rest_framework.filters import SearchFilter


class ItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = ItemFilter
    pagination_class = CustomPagination
    search_fields = ["name", "batches__batch_number", "barcode"]
