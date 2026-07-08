import django_filters
from jobs.models import Refund


class RefundFilter(django_filters.FilterSet):
    reason = django_filters.CharFilter(field_name="reason", lookup_expr="iexact")
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
    type = django_filters.CharFilter(field_name="type", lookup_expr="iexact")
    date_range = django_filters.DateFromToRangeFilter(field_name="created_at")

    class Meta:
        model = Refund
        fields = ["reason", "status", "date_range", "type"]
