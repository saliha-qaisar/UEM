from rest_framework.serializers import (
    ModelSerializer,
    SerializerMethodField,
    PrimaryKeyRelatedField,
)
from django.contrib.contenttypes.models import ContentType

from jobs.models import Package, PackageService, SegregationType
from jobs.serializers import SegregationTypeBasicSerializer
from jobs.serializers.seggregationn_type_serializer import SegregationTypeSerializer
from users.serializers import CoordinatorBasicSerializer


class PackageServiceSerializer(ModelSerializer):
    segregation = SegregationTypeBasicSerializer(read_only=True)
    segregation_id = PrimaryKeyRelatedField(
        queryset=SegregationType.objects.all(), source="segregation", write_only=True
    )

    class Meta:
        model = PackageService
        fields = [
            "id",
            "segregation",
            "segregation_id",
            "duration_hours",
            "workers_count",
        ]


class PackageSerializer(ModelSerializer):
    banner = SerializerMethodField()
    services = PackageServiceSerializer(
        source="packageservice_set", many=True, read_only=True
    )
    subscriber_count = SerializerMethodField()

    class Meta:
        model = Package
        fields = [
            "id",
            "name",
            "description",
            "plan_type",
            "services",
            "total_price",
            "discount",
            "flat_price",
            "per_visit_duration",
            "workers_count",
            "frequency_type",
            "visits_count",
            "payment_term",
            "validity",
            "status",
            "banner",
            "coordinator",
            "subscriber_count",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # representation["services"] = SegregationTypeBasicSerializer(
        #     instance.services, many=True
        # ).data
        representation["coordinator"] = CoordinatorBasicSerializer(
            instance.coordinator
        ).data
        return representation

    def get_banner(self, obj):
        from jobs.models.media import Media

        """
        This function is related to  { banner = ( serializers.SerializerMethodField() ) }
        It fetches all media for a subscription and append it to that subscription in banner field.
        attachments don't exist on Model Level.

        """

        content_type = ContentType.objects.get_for_model(Package)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return [
            {
                "media_url": media.oss_object_key,
            }
            for media in media_qs
        ]

    def get_subscriber_count(self, obj):
        return obj.subscription.count()


class PackageCreateSerializer(ModelSerializer):
    services = PackageServiceSerializer(many=True, write_only=True)
    subscriber_count = SerializerMethodField()
    banner = SerializerMethodField()

    class Meta:
        model = Package
        fields = [
            "name",
            "description",
            "plan_type",
            "services",
            "total_price",
            "discount",
            "flat_price",
            "per_visit_duration",
            "workers_count",
            "frequency_type",
            "visits_count",
            "payment_term",
            "validity",
            "status",
            "coordinator",
            "subscriber_count" "banner",
        ]

    def create(self, validated_data):
        services_data = validated_data.pop("services", [])
        package = Package.objects.create(**validated_data)
        for service in services_data:
            PackageService.objects.create(package=package, **service)
        return package

    def get_subscriber_count(self, obj):
        return obj.subscription.count()

    def get_banner(self, obj):
        from jobs.models.media import Media

        """
        This function is related to  { banner = ( serializers.SerializerMethodField() ) }
        It fetches all media for a subscription and append it to that subscription in banner field.
        attachments don't exist on Model Level.

        """

        content_type = ContentType.objects.get_for_model(Package)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return [
            {
                "media_url": media.oss_object_key,
            }
            for media in media_qs
        ]
