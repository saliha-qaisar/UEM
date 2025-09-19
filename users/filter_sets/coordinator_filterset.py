import django_filters
from users.models import Coordinator


class CoordinatorFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(lookup_expr="in")
    designation = django_filters.BaseInFilter(method="filter_by_designation")

    class Meta:
        model = Coordinator
        fields = ["status", "designation"]

    def filter_by_designation(self, queryset, name, value):
        return queryset.filter(designation__name__in=value)
