from rest_framework.serializers import ModelSerializer
from jobs.models import Slot

from users.serializers import EmployeeSerializer


class SlotSerializer(ModelSerializer):

    class Meta:
        model = Slot
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        from jobs.serializers import SegregationTypeSerializer

        representation["employees"] = (
            EmployeeSerializer(instance.employees, many=True).data
            if instance.employees
            else None
        )
        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data
        return representation
