from django_filters import rest_framework as filters
from django.db.models import Max, Q, F, Sum
from inventories.models import InventoryRequest


class InventoryRequestFilter(filters.FilterSet):

    class Meta:
        model = InventoryRequest
        fields = ["status"]
