from rest_framework.serializers import ModelSerializer, SerializerMethodField
from jobs.models import Slot, SlotEmployee

from users.serializers import EmployeeSerializer


class SlotEmployeeSerializer(ModelSerializer):
    """Serializer for employees in a slot, including job_count."""

    employee_name = SerializerMethodField()
    employee_skills = SerializerMethodField()
    employee_type = SerializerMethodField()

    class Meta:
        model = SlotEmployee
        fields = [
            "employee",
            "employee_name",
            "employee_skills",
            "employee_type",
            "job_count",
        ]

    def get_employee_name(self, obj):
        return obj.employee.first_name

    def get_employee_skills(self, obj):
        return [skill.name for skill in obj.employee.skills.all()]

    def get_employee_type(self, obj):
        return obj.employee._get_user_type()


class SlotSerializer(ModelSerializer):
    employees = SlotEmployeeSerializer(
        source="slotemployee_set", many=True
    )  # Use through table

    class Meta:
        model = Slot
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        from jobs.serializers import SegregationTypeSerializer

        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data
        return representation
