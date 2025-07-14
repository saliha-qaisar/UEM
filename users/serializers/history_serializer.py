from dataclasses import asdict

from rest_framework import serializers

from users.enums import HistoryType
from users.models import Designation, Employee


class HistorySerializer(serializers.Serializer):
    """
    Serializer for History.
    """

    id = serializers.IntegerField()
    name = serializers.CharField(read_only=True)
    start_date = serializers.DateField()
    end_date = serializers.DateField(allow_null=True)

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        data = instance if isinstance(instance, dict) else asdict(instance)
        data_type = self.context.get("data_type")
        id = data.get("id")
        if id and data_type == HistoryType.DESIGNATION:
            try:
                designation = Designation.objects.get(pk=id)
                data["name"] = designation.name
            except Designation.DoesNotExist:
                data["name"] = None
        elif id and data_type == HistoryType.REPORTING_TO:
            employee_reporting_to = data_type = self.context.get("employee_data")
            data.update(employee_reporting_to)
        return data
