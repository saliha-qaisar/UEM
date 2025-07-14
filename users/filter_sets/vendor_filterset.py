import django_filters

from users.models import Vendor


class VendorFilter(django_filters.FilterSet):
    company_name = django_filters.BaseInFilter(lookup_expr="in")

    class Meta:
        model = Vendor
        fields = ["company_name"]
