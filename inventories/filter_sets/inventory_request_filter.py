from django_filters import rest_framework as filters
from django.db.models import Max, Q, F, Sum
from inventories.models import InventoryRequest
from rest_framework.filters import BaseFilterBackend
from django.db.models import Q


class InventoryRequestFilter(filters.FilterSet):

    class Meta:
        model = InventoryRequest
        fields = ["status"]


class InventoryRequestItemSearchFilter(BaseFilterBackend):
    def filter_queryset(self, request, queryset, view):

        search_query = request.query_params.get('search', None)
        if search_query:
            queryset = queryset.filter(
                Q(inventory_request_items__item__name__icontains=search_query)
                | Q(inventory_request_items__item__id__icontains=search_query)
                | Q(inventory_request_items__item__barcode__icontains=search_query)
            ).distinct()
        return queryset
