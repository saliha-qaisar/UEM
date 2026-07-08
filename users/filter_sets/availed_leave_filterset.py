import django_filters
from users.models import AvailedLeave
from django.db.models import Q


class AvailedLeaveFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(method="filter_status")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = AvailedLeave
        fields = ["status"]

    def filter_status(self, queryset, name, value):
        if "History" in value:

            value = list(set(value) - {"History"})
            value.extend(["Approved", "Rejected"])
        return queryset.filter(**{f"{name}__in": value})

    def filter_search(self, queryset, name, value):
        if not value:
            return queryset

        parts = value.strip().split()

        if len(parts) == 1:
            return queryset.filter(
                Q(assigned_leave__employee__first_name__icontains=parts[0])
                | Q(assigned_leave__employee__last_name__icontains=parts[0])
            ).distinct()

        first_name = " ".join(parts[:-1])
        last_name = parts[-1]

        return queryset.filter(
            assigned_leave__employee__first_name__iexact=first_name,
            assigned_leave__employee__last_name__iexact=last_name,
        ).distinct()
