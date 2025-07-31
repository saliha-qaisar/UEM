from datetime import datetime
import django_filters
from django_filters import rest_framework as filters
from django.db.models import Q
from jobs.enums.adds_on_type import AddsOnType
from jobs.models import Invoice
import json


class InvoiceFilter(django_filters.FilterSet):
    category = django_filters.BaseInFilter(method="filter_by_category")
    sub_category = django_filters.BaseInFilter(method="filter_by_subcategory")
    payment_type = django_filters.BaseInFilter(method="filter_by_payment_type")
    date_range = filters.CharFilter(
        method="filter_by_date_range",
        label="Filter by Date Range",
    )

    def filter_by_category(self, queryset, name, value):

        return queryset.filter(
            Q(job__segregation_type__category__parent_category__name__in=value)
            | Q(
                job__add_on_services__segregation_type__category__parent_category__name__in=value
            )
        ).distinct()

    def filter_by_subcategory(self, queryset, name, value):
        return queryset.filter(
            Q(job__segregation_type__category__name__in=value)
            | Q(job__add_on_services__segregation_type__category__name__in=value)
        ).distinct()

    def filter_by_date_range(self, queryset, name, value):

        value = json.loads(value)
        start_date = datetime.strptime(value["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(value["end_date"], "%Y-%m-%d").date()

        return queryset.filter(invoice_date__gte=start_date, invoice_date__lte=end_date)

    def filter_by_payment_type(self, queryset, name, value):

        if isinstance(value, list):
            value = value[0]

        #
        if value in ["service"]:

            return queryset.filter(job__add_on_services__isnull=True).distinct()

        elif value == "additional_hours":
            return queryset.filter(
                job__add_on_services__adds_on_type=AddsOnType.HOURS.value
            ).distinct()

        elif value in ["additional_service"]:

            return queryset.filter(
                job__add_on_services__adds_on_type=AddsOnType.SERVICES.value
            ).distinct()

        elif value in ["inventory"]:
            from inventories.enums import InventoryRequestStatus

            excluded_statuses = [
                InventoryRequestStatus.PENDING_PAYMENT.value,
                InventoryRequestStatus.REJECTED.value,
            ]

            return (
                queryset.filter(job__inventory_requests__status__isnull=False)
                .filter(~Q(job__inventory_requests__status__in=excluded_statuses))
                .distinct()
            )
        else:
            raise ValueError("Invalid payment type")

    class Meta:
        model = Invoice
        fields = ["category", "sub_category", "payment_type", "date_range"]
