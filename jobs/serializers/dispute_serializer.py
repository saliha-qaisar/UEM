from rest_framework import serializers
from jobs.models import Dispute
from jobs.serializers import (
    JobForInvoiceSerializer,
    JobAddsOnForDisputeSerializer,
    JobSerializer,
    JobForDisputeSerializer,
)

from users.serializers import CoordinatorBasicSerializer

from inventories.serializers import InventoryRequestForDisputeSerializer

from django.contrib.contenttypes.models import ContentType


class DisputeSerializer(serializers.ModelSerializer):
    media = serializers.SerializerMethodField()

    class Meta:
        model = Dispute
        fields = '__all__'
        read_only_fields = ['resolved_at', 'created_at', 'updated_at', "media"]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['job'] = JobForDisputeSerializer(instance.job).data
        representation['job_adds_on_request'] = (
            JobAddsOnForDisputeSerializer(instance.job_adds_on_request).data
            if instance.job_adds_on_request
            else None
        )
        representation['inventory_request'] = (
            InventoryRequestForDisputeSerializer(instance.inventory_request).data
            if instance.inventory_request
            else None
        )

        representation['resolved_by'] = (
            CoordinatorBasicSerializer(instance.resolved_by).data
            if instance.resolved_by
            else None
        )

        return representation

    def get_media(self, obj):
        from jobs.models.media import Media

        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a category and append it to that category in segregation_types field.
        attachments don't exist on Model Level.

        """

        content_type = ContentType.objects.get_for_model(Dispute)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return [
            {
                "media_url": media.oss_object_key,
            }
            for media in media_qs
        ]
