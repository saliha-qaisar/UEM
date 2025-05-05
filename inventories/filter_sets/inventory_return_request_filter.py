from datetime import datetime, time
import json
from django_filters import rest_framework as filters
from django.db.models import Max, Q, F, Sum
from inventories.models import InventoryReturnRequest
from rest_framework.filters import BaseFilterBackend
from django.db.models import Q


class InventoryReturnRequestFilter(filters.FilterSet):
    item_id = filters.CharFilter(
        field_name="item_assignment__item_instance__batch__item__id",
        lookup_expr="icontains",
    )
    worker_name = filters.CharFilter(
        field_name="item_assignment__inventory_request__employee__first_name",
        lookup_expr="icontains",
    )
    barcode = filters.CharFilter(
        field_name="item_assignment__item_instance__batch__batch_number",
        lookup_expr="icontains",
    )
    date_range = filters.CharFilter(
        method="filter_by_date_range",
        label="Filter by Date Range",
    )

    class Meta:
        model = InventoryReturnRequest
        fields = ["item_id", "worker_name", "date_range", "barcode"]

    def filter_by_date_range(self, queryset, name, value):
        value = json.loads(value)
        start_date = datetime.strptime(value["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(value["end_date"], "%Y-%m-%d").date()

        return queryset.filter(
            updated_at__date__gte=start_date, updated_at__date__lte=end_date
        )


class InventoryReturnRequestItemSearchFilter(BaseFilterBackend):
    def filter_queryset(self, request, queryset, view):

        search_query = request.query_params.get("search", None)
        if search_query:
            queryset = queryset.filter(
                Q(status=search_query)
                | Q(
                    item_assignment__inventory_request__employee__first_name__icontains=search_query
                )
                | Q(
                    item_assignment__item_instance__batch__item__name__icontains=search_query
                )
            ).distinct()
        return queryset
