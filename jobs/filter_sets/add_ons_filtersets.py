import django_filters
from jobs.models import JobAddsOnRequest


class JobAddOnFilter(django_filters.FilterSet):
    Job = django_filters.BaseInFilter(field_name="job__id", lookup_expr="exact")
    add_on_type = django_filters.BaseInFilter(
        field_name="add_on_type", lookup_expr="exact"
    )
    status = django_filters.BaseInFilter(field_name="status", lookup_expr="exact")

    class Meta:
        model = JobAddsOnRequest
        fields = ["job", "add_on_type", "status"]
