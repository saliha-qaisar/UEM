import django_filters

from users.models import ServiceProvider


class ServiceProviderFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(field_name="status", lookup_expr="in")
    is_active = django_filters.BooleanFilter(field_name="is_active")
    is_blocked = django_filters.BooleanFilter(field_name="is_blocked")
    skill = django_filters.BaseInFilter(field_name="skills__name", lookup_expr="in")

    class Meta:
        model = ServiceProvider
        fields = ["status", "is_active", "is_blocked", "skill"]
