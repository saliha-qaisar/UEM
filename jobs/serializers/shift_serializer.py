from rest_framework.serializers import ModelSerializer

from jobs.models import Shift
from jobs.serializers import CalendarSerializer


class ShiftSerializer(ModelSerializer):

    class Meta:
        model = Shift
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["calendar"] = (
            CalendarSerializer(instance.calendar).data if instance.calendar else None
        )
        return representation
