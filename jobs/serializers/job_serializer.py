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

        return representation
