from django_filters import rest_framework as filters
from django.db.models import Max, Q, F, Sum
import django_filters
from inventories.models import InventoryDelivery


class InventoryDeliveryFilter(filters.FilterSet):
    status = django_filters.CharFilter(field_name="status", lookup_expr="exact")

    class Meta:
        model = InventoryDelivery
        fields = ["status"]
