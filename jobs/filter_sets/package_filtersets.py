import django_filters
from jobs.models import Package


class PackageFilter(django_filters.FilterSet):
    plan_type = django_filters.CharFilter(field_name="plan_type", lookup_expr="iexact")
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
    frequency = django_filters.CharFilter(
        field_name="frequency_type", lookup_expr="iexact"
    )

    class Meta:
        model = Package
        fields = ["plan_type", "status", "frequency"]
