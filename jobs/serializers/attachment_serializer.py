from rest_framework import serializers

from jobs.models import Attachment


class AttachmentSerializer(serializers.ModelSerializer):
    media = serializers.FileField()

    class Meta:
        model = Attachment
        fields = ["job", "media", "upload_by", "category", "service_provider"]
