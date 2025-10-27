from datetime import datetime
import django_filters
from django_filters import rest_framework as filters
from django.db.models import Q
from rest_framework.filters import BaseFilterBackend
from jobs.constants import (
    EMPLOYEE_POST_JOB_STATUSES,
    EMPLOYEE_PRE_JOB_STATUSES,
    PAID_STATE,
)
from jobs.enums import EmployeeJobStatus
from jobs.enums import RefundPaymentStatus
from jobs.models import Job, JobEmployee
import json


class JobFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(method="filter_by_status")
    start_date = django_filters.DateFilter(
        field_name="booking__date", lookup_expr="exact"
    )
    category = django_filters.CharFilter(method="filter_by_category")
    employee_names = django_filters.CharFilter(method="filter_by_employee_names")
    date_range = filters.CharFilter(
        method="filter_by_date_range",
        label="Filter by Date Range",
    )

    def filter_by_status(self, queryset, name, value):
        if not value:
            return queryset

        lower_values = (
            [v.lower() for v in value] if isinstance(value, list) else [value.lower()]
        )

        if "paid" in lower_values:
            return queryset.filter(status__in=PAID_STATE)
        elif "refunded" in lower_values:
            return queryset.filter(
                invoices__status=RefundPaymentStatus.REFUNDED
            ).distinct()
        else:
            return queryset.filter(status__in=value)

    # TODO Will have to handle for dynamic depth
    def filter_by_category(self, queryset, name, value):
        return queryset.filter(Q(segregation_type__name=value))

    def filter_by_employee_names(self, queryset, name, value):
        names = value.split(",")
        return queryset.filter(employees__first_name__in=names).distinct()

    def filter_by_date_range(self, queryset, name, value):

        value = json.loads(value)
        start_date = datetime.strptime(value["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(value["end_date"], "%Y-%m-%d").date()

        return queryset.filter(
            booking__date__gte=start_date, booking__date__lte=end_date
        )

    class Meta:
        model = Job
        fields = ["status", "start_date", "category", "date_range"]


class EmployeeJobFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(method="filter_by_status")
    start_date = django_filters.DateFilter(
        field_name="job__booking__date", lookup_expr="exact"
    )

    def filter_by_status(self, queryset, name, value):
        if value.lower() == "active":
            return queryset.filter(status__in=EMPLOYEE_PRE_JOB_STATUSES)
        elif value.lower() == "postactive":
            return queryset.filter(status__in=EMPLOYEE_POST_JOB_STATUSES)
        elif value.lower() == "upcoming":
            return queryset.filter(status=EmployeeJobStatus.EMPLOYEE_ACCEPTED.value)
        else:
            return queryset.filter(status=value)

    class Meta:
        model = JobEmployee
        fields = ["status", "start_date"]


from django.db.models import Q


class ServiceProviderSearchFilter(BaseFilterBackend):
    def filter_queryset(self, request, queryset, view):
        search_term = request.query_params.get("search", None)
        if not search_term:
            return queryset
        general_queryset = (
            queryset.filter(
                Q(status__icontains=search_term)
                | Q(client__first_name__icontains=search_term)
                | Q(client__phone_number__icontains=search_term)
                | Q(employees__first_name__icontains=search_term)
                | Q(employees__phone_number__icontains=search_term)
                | Q(segregation_type__name__icontains=search_term)
                | Q(segregation_type__category__name__icontains=search_term)
                | Q(
                    segregation_type__category__parent_category__name__icontains=search_term
                )
                | Q(booking__start_time__icontains=search_term)
            )
            .distinct()
            .prefetch_related("employees")
        )

        service_provider_queryset = queryset.filter(
            Q(employees__serviceprovider__company_name__icontains=search_term)
        ).distinct()

        combined_queryset = general_queryset | service_provider_queryset

        return combined_queryset
