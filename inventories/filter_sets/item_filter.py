from django_filters import rest_framework as filters
from django.db.models import Max, Q, F
from inventories.models import Item


class ItemFilter(filters.FilterSet):
    vendor = filters.CharFilter(field_name="inventory__vendor__id", lookup_expr="exact")

    employee = filters.CharFilter(
        method="filter_by_employee",
        label="Filter by items currently assigned to an employee",
    )

    class Meta:
        model = Item
        fields = ["name", "description", "vendor", "barcode", "employee"]

    def filter_by_employee(self, queryset, name, value):
        """
        Filters items currently assigned to a specific employee, sorted by latest assignment time.
        """
        queryset = queryset.annotate(
            latest_assigned_on=Max("instances__assigned_items__assigned_on")
        )

        return queryset.filter(
            Q(instances__assigned_items__employee_id=value)
            & Q(instances__assigned_items__assigned_on=F("latest_assigned_on"))
            & Q(instances__assigned_items__is_system=False)
            & Q(instances__assigned_items__job__isnull=True)
        )
