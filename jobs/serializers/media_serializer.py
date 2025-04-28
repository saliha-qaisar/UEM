from rest_framework import serializers
from jobs.models import Media


class MediaSerializer(serializers.ModelSerializer):
    media = serializers.FileField()

    class Meta:
        model = Media
        fields = [
            "id",
            "media",
            "upload_at",
            "upload_by",
            "metadata",
            "content_type",
            "object_id",
        ]
        read_only_fields = ["metadata", "upload_at", "upload_by"]
