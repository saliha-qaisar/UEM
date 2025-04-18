from rest_framework.serializers import ModelSerializer
from users.serializers import ClientSerializer, EmployeeSerializer

from jobs.serializers import (
    AttachmentSerializer,
)
from jobs.models import Job, JobEmployee


class JobEmployeeSerializer(ModelSerializer):
    employee = EmployeeSerializer()

    class Meta:
        model = JobEmployee
        fields = ["employee", "count", "status"]


class JobBasicSerializer(ModelSerializer):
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

        return representation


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
        employees_data = JobEmployee.objects.filter(job=instance)
        representation["employees"] = JobEmployeeSerializer(
            employees_data, many=True
        ).data
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeSerializer,
        )

        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data

        return representation
