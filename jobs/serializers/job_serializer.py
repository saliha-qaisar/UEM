from rest_framework.serializers import ModelSerializer
from users.serializers import ClientSerializer, EmployeeSerializer

from jobs.serializers import (
    JobSubCategorySerializer,
    JobCategorySerializer,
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
        representation["job_category"] = JobCategorySerializer(
            instance.job_category
        ).data
        representation["job_subcategory"] = JobSubCategorySerializer(
            instance.job_subcategory
        ).data
        return representation
