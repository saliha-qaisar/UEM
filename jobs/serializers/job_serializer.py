from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers
from users.serializers import ClientSerializer, EmployeeSerializer
from jobs.models import Job, JobEmployee, Media
from rest_framework.serializers import ModelSerializer, SerializerMethodField
from jobs.utils.job_utility import get_category_hierarchy
from users.serializers import ClientSerializer, EmployeeSerializer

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

    media = serializers.SerializerMethodField()
    inventory_prices = SerializerMethodField()
    category = SerializerMethodField()
    sub_category = SerializerMethodField()
    date = SerializerMethodField()
    start_time = SerializerMethodField()
    end_time = SerializerMethodField()

    def get_date(self, obj):
        return obj.booking.date if hasattr(obj, "booking") else None

    def get_start_time(self, obj):
        return obj.booking.start_time if hasattr(obj, "booking") else None

    def get_end_time(self, obj):
        return obj.booking.end_time if hasattr(obj, "booking") else None

    def get_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)

        return category_hierarchy[1] if category_hierarchy else None

    def get_sub_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)
        return category_hierarchy[0] if len(category_hierarchy) > 1 else None

    def get_inventory_prices(self, obj):
        return get_inventory_price_against_a_job(obj)

    class Meta:
        model = Job
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        from jobs.serializers import (
            SegregationTypeBasicSerializer,
        )

        representation["segregation_type"] = SegregationTypeBasicSerializer(
            instance.segregation_type
        ).data

        return representation

    def get_media(self, obj):
        from jobs.serializers import MediaSerializer

        content_type = ContentType.objects.get_for_model(obj)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return MediaSerializer(media_qs, many=True).data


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
