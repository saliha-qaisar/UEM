from django.db.models import (
    DecimalField,
    ExpressionWrapper,
    F,
    Max,
    OuterRef,
    Q,
    Subquery,
    Sum,
)
from django.db.models.functions import Coalesce
from django_filters import rest_framework as filters

from inventories.models import Item
from inventories.models.batch import Batch


class ItemFilter(filters.FilterSet):
    vendor = filters.CharFilter(
        method="filter_by_vendor",
        label="Filter by vendors",
    )
    quantity = filters.CharFilter(
        method="filter_by_quantity",
        label="Filter by items quantity available",
    )
    category = filters.CharFilter(
        method="filter_by_category",
        label="Filter by items quantity available",
    )

    class Meta:
        model = Item
        fields = ["name", "category", "quantity", "vendor"]

    def filter_by_category(self, queryset, name, value):
        """
        Filters items by vendor related to the inventory.
        """

        return queryset.filter(category__name=value)

    def filter_by_vendor(self, queryset, name, value):
        """
        Filters items by vendor related to the inventory.
        """

        return queryset.filter(batches__inventory__vendor__company_name=value)

    def filter_by_quantity(self, queryset, name, value):
        """
        Filters items based on the total quantity across all batches.
        Allows filtering by items that have a quantity greater than, less than, or equal to a specified value.
        """
        queryset = queryset.annotate(
            total_quantity=Coalesce(Sum("batches__quantity"), 0)
        )
        if value:
            try:
                value = int(value)
                value = int(value)
                queryset = queryset.filter(total_quantity=value)
            except ValueError:

                return queryset.none()  # Return

        return queryset
