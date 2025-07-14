import django_filters

from users.models import Client


class ClientFilter(django_filters.FilterSet):
    status = django_filters.BaseInFilter(lookup_expr="in")
    first_name = django_filters.BaseInFilter(lookup_expr="in")
    last_name = django_filters.BaseInFilter(lookup_expr="in")
    phone = django_filters.BaseInFilter(lookup_expr="in")

    class Meta:
        model = Client
        fields = ["first_name", "last_name", "phone", "status"]
