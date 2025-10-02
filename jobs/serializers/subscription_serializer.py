from rest_framework.serializers import ModelSerializer, SerializerMethodField
from django.contrib.contenttypes.models import ContentType

from jobs.models import Subscription


class SubscriptionSerializer(ModelSerializer):
    banner = SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            "id",
            "name",
            "plan",
            "client",
            "start_date",
            "ending_date",
            "is_active",
            "banner",
            "next_execution_date",
        ]

    def get_banner(self, obj):
        from jobs.models.media import Media

        """
        This function is related to  { banner = ( serializers.SerializerMethodField() ) }
        It fetches all media for a subscription and append it to that subscription in banner field.
        attachments don't exist on Model Level.

        """

        content_type = ContentType.objects.get_for_model(Subscription)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return [
            {
                "media_url": media.oss_object_key,
            }
            for media in media_qs
        ]
