from rest_framework.serializers import ModelSerializer

from jobs.models import Calendar


class CalendarSerializer(ModelSerializer):

    class Meta:
        model = Calendar
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        from users.serializers import EmployeeSerializer

        representation = super().to_representation(instance)
        representation["employee"] = (
            EmployeeSerializer(instance.employee).data if instance.employee else None
        )
        return representation
