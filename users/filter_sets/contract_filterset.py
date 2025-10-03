import django_filters
from users.models import Contract


class ContractFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")

    class Meta:
        model = Contract
        fields = ["status"]
