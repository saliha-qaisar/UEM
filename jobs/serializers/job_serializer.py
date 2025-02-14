from rest_framework.serializers import ModelSerializer
from users.serializers import ClientSerializer, EmployeeSerializer

from jobs.serializers import (
    AttachmentSerializer,
)
from jobs.models import Job


class JobSerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    attachments = AttachmentSerializer(many=True, required=False)

    class Meta:
        model = Job
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        representation["employees"] = (
            EmployeeSerializer(instance.employees, many=True).data
            if instance.employees
            else None
        )
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeSerializer,
        )

        representation["Segregation_type"] = SegregationTypeSerializer(
            instance.Segregation_type
        ).data
        return representation
