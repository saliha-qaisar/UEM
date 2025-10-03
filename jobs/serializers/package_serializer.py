from rest_framework.serializers import ModelSerializer, SerializerMethodField
from django.contrib.contenttypes.models import ContentType

from jobs.models import Package
from jobs.serializers import SegregationTypeBasicSerializer
from users.serializers import CoordinatorBasicSerializer


class PackageSerializer(ModelSerializer):
    banner = SerializerMethodField()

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
            "validity_days",
            "status",
            "banner",
            "coordinator",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["services"] = SegregationTypeBasicSerializer(
            instance.services, many=True
        ).data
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
