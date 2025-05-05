from django.contrib.contenttypes.models import ContentType
from rest_framework.serializers import ModelSerializer
from rest_framework import serializers
from users.serializers import ClientSerializer, EmployeeSerializer
from jobs.models import Job, JobEmployee, Media


class JobEmployeeSerializer(ModelSerializer):
    employee = EmployeeSerializer()

    class Meta:
        model = JobEmployee
        fields = ["employee", "count", "status"]


class JobSerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    media = serializers.SerializerMethodField()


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

    def get_media(self, obj):
        from jobs.serializers import MediaSerializer

        content_type = ContentType.objects.get_for_model(obj)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return MediaSerializer(media_qs, many=True).data
