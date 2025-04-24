import django_filters
from users.models import AvailedLeave


class AvailedLeaveFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(lookup_expr="in")

    class Meta:
        model = AvailedLeave
        fields = ["status"]
