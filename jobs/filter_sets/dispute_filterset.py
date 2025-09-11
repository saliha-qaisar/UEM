import django_filters
from jobs.models import Dispute


class DisputeFilter(django_filters.FilterSet):
    reason = django_filters.CharFilter(field_name="reason", lookup_expr="iexact")
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
    date_range = django_filters.DateFromToRangeFilter(field_name="created_at")

    class Meta:
        model = Dispute
        fields = ["reason", "status", "date_range"]
