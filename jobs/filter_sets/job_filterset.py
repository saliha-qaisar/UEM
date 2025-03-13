import django_filters
from django.db.models import Q

from jobs.constants import EMPLOYEE_POST_JOB_STATUSES, EMPLOYEE_PRE_JOB_STATUSES
from jobs.enums import JobStatus
from jobs.models import Job


class JobFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(method="filter_by_status")
    start_date = django_filters.DateFilter(
        field_name="booking__date", lookup_expr="exact"
    )
    category = django_filters.CharFilter(method="filter_by_category")
    employee_names = django_filters.CharFilter(method="filter_by_employee_names")

    # TODO Will have to handle for dynamic depth
    def filter_by_category(self, queryset, name, value):
        return queryset.filter(
            Q(segregation_type__category__parent_category__name=value)
        )

    def filter_by_employee_names(self, queryset, name, value):
        names = value.split(",")
        return queryset.filter(employees__first_name__in=names).distinct()

    def filter_by_status(self, queryset, name, value):
        if value.lower() == "active":
            return (
                queryset.filter(status__in=EMPLOYEE_PRE_JOB_STATUSES)
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related("employees")
            )
        elif value.lower() == "postactive":
            return (
                queryset.filter(status__in=EMPLOYEE_POST_JOB_STATUSES)
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related("employees")
            )
        elif value.lower() == "upcoming":
            return (
                queryset.filter(status=JobStatus.EMPLOYEE_ACCEPTED.value)
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related("employees")
            )
        else:
            return (
                queryset.filter(status=value)
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related("employees")
            )

    class Meta:
        model = Job
        fields = ["status", "start_date", "category", "employee_names"]
