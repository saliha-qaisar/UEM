from django_filters import rest_framework as filters
from django.db.models import Max, Q, F, Sum
from inventories.models import Item


class ItemFilter(filters.FilterSet):
    vendor = filters.CharFilter(
        method="filter_by_vendor",
        label="Filter by vendors",
    )
    quantity = filters.CharFilter(
        method="filter_by_quantity",
        label="Filter by items quantity available",
    )
    category = filters.CharFilter(
        method="filter_by_category",
        label="Filter by items quantity available",
    )

    class Meta:
        model = Item
        fields = ["name", "category", "quantity", "vendor"]

    # def filter_by_employee(self, queryset, name, value):
    #     """
    #     Filters items currently assigned to a specific employee, sorted by latest assignment time.
    #     """
    #     queryset = queryset.annotate(
    #         latest_assigned_on=Max("instances__assigned_items__assigned_on")
    #     )

    #     return queryset.filter(
    #         Q(instances__assigned_items__employee_id=value)
    #         & Q(instances__assigned_items__assigned_on=F("latest_assigned_on"))
    #         & Q(instances__assigned_items__is_system=False)
    #         & Q(instances__assigned_items__job__isnull=True)
    #     )
    def filter_by_category(self, queryset, name, value):
        """
        Filters items by vendor related to the inventory.
        """
        # Filter based on the vendor related to the Inventory model in the Batch model
        return queryset.filter(category__name=value)

    def filter_by_vendor(self, queryset, name, value):
        """
        Filters items by vendor related to the inventory.
        """
        # Filter based on the vendor related to the Inventory model in the Batch model
        return queryset.filter(batches__inventory__vendor__company_name=value)

    def filter_by_quantity(self, queryset, name, value):
        """
        Filters items based on the total quantity across all batches.
        Allows filtering by items that have a quantity greater than, less than, or equal to a specified value.
        """
        queryset = queryset.annotate(total_quantity=Sum("batches__quantity"))

        if value:
            try:
                value = int(value)  # Convert the value to an integer for comparison
                queryset = queryset.filter(total_quantity=value)
            except ValueError:
                # Handle the case where 'value' cannot be converted to an integer
                return queryset.none()  # Return

        return queryset
