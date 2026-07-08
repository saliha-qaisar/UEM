from datetime import datetime
import json
from django_filters import rest_framework as filters
from django.db.models import Q
from inventories.models import InventoryRequest
from rest_framework.filters import BaseFilterBackend


class InventoryRequestFilter(filters.FilterSet):
    employee = filters.CharFilter(
        field_name="employee__first_name", lookup_expr="icontains"
    )
    job = filters.CharFilter(field_name="job__id", lookup_expr="exact")
    date_range = filters.CharFilter(
        method="filter_by_date_range",
        label="Filter by Date Range",
    )
    status = filters.CharFilter(field_name="status", lookup_expr="exact")

    class Meta:
        model = InventoryRequest
        fields = ["employee", "job", "date_range", "status"]

    def filter_by_date_range(self, queryset, name, value):
        value = json.loads(value)
        start_date = datetime.strptime(value["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(value["end_date"], "%Y-%m-%d").date()

        return queryset.filter(
            updated_at__date__gte=start_date, updated_at__date__lte=end_date
        )


class InventoryRequestItemSearchFilter(BaseFilterBackend):
    def filter_queryset(self, request, queryset, view):

        search_query = request.query_params.get("search", None)
        if search_query:
            queryset = queryset.filter(
                Q(employee__first_name__icontains=search_query)
                | Q(delivery_mode=search_query)
                | Q(
                    inventory_deliveries__delivery_worker__first_name__icontains=search_query
                )
                | Q(job__id__icontains=search_query)
                | Q(status=search_query)
            ).distinct()
        return queryset
