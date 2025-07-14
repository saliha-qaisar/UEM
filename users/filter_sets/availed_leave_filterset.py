import django_filters

from users.models import AvailedLeave


class AvailedLeaveFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(method="filter_status")

    class Meta:
        model = AvailedLeave
        fields = ["status"]

    def filter_status(self, queryset, name, value):
        if "History" in value:

            value = list(set(value) - {"History"})
            value.extend(["Approved", "Rejected"])
        return queryset.filter(**{f"{name}__in": value})
