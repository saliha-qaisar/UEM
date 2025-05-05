from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers
from users.serializers import ClientSerializer, EmployeeSerializer
from jobs.models import Job, JobEmployee, Media
from rest_framework.serializers import ModelSerializer, SerializerMethodField
from jobs.serializers import (
    AttachmentSerializer,
)
from inventories.utils import get_inventory_price_against_a_job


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
    inventory_prices = SerializerMethodField()

    def get_inventory_prices(self, obj):
        return get_inventory_price_against_a_job(obj)

    class Meta:
        model = Job
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeSerializer,
        )

        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data

        return representation


class JobSerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    media = serializers.SerializerMethodField()
    inventory_prices = SerializerMethodField()

    class Meta:
        model = Job
        fields = "__all__"

    def get_inventory_prices(self, obj):
        return get_inventory_price_against_a_job(obj)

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
