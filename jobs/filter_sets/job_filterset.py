import django_filters
from django.db.models import Q
from jobs.models import Job


class JobFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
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

    class Meta:
        model = Job
        fields = ["status", "start_date", "category", "employee_names"]
