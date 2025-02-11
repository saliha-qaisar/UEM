from rest_framework.serializers import ModelSerializer, PrimaryKeyRelatedField
from jobs.models import Calendar
from users.models.employee import Employee
from users.serializers import EmployeeSerializer


class CalendarSerializer(ModelSerializer):

    class Meta:
        model = Calendar
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["employee"] = (
            EmployeeSerializer(instance.employee).data if instance.employee else None
        )
        return representation
