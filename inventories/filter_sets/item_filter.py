from django_filters import rest_framework as filters
from inventories.models import Item


class ItemFilter(filters.FilterSet):
    vendor = filters.CharFilter(
        field_name="inventory__vendor__name", lookup_expr='icontains'
    )
    vendor_email = filters.CharFilter(
        field_name="inventory__vendor__email", lookup_expr='icontains'
    )

    class Meta:
        model = Item
        fields = ['name', 'description', 'vendor', 'vendor_email', 'barcode']
