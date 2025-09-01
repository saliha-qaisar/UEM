from rest_framework import serializers
from users.models import AvailedLeave
from users.serializers import AssignedLeaveSerializer
from django.contrib.contenttypes.models import ContentType
from jobs.models import Media


class AvailedLeaveSerializer(serializers.ModelSerializer):
    media_urls = serializers.SerializerMethodField()

    class Meta:
        model = AvailedLeave
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["assigned_leave"] = AssignedLeaveSerializer(
            instance.assigned_leave
        ).data
        return representation

    def get_media_urls(self, obj):

        media_qs = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.id,
        )

        urls = [m.oss_object_key if m.oss_object_key else None for m in media_qs]

        return urls
