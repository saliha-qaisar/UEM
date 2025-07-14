from django.db.models import F, Max, Q, Sum
from django_filters import rest_framework as filters

from inventories.models import PurchaseOrder


class PurchaseOrderFilter(filters.FilterSet):
    company_name = filters.CharFilter(
        method="filter_by_company_name",
        label="Filter by Company Name",
    )
    item = filters.CharFilter(
        method="filter_by_item",
        label="Filter by Item Id ",
    )

    class Meta:
        model = PurchaseOrder
        fields = ["company_name", "order_date", "item"]

    def filter_by_company_name(self, queryset, name, value):
        """
        Filters Purchase order by vendor company name.
        """

        return queryset.filter(vendor__company_name=value)

    def filter_by_item(self, queryset, name, value):
        """
        Filters Purchase order by vendor company name.
        """

        return queryset.filter(line_items__item__name=value)
