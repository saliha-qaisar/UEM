from rest_framework import serializers
from jobs.models import Media


class MediaSerializer(serializers.ModelSerializer):
    media = serializers.FileField()

    class Meta:
        model = Media
        fields = [
            "id",
            "media",
            "oss_object_key",
            "upload_at",
            "upload_by",
            "metadata",
            "content_type",
            "object_id",
        ]
        read_only_fields = ["metadata", "upload_at", "upload_by"]


class GenerateSignedURLSerializer(serializers.Serializer):
    file_name = serializers.CharField()
    content_type = serializers.CharField()


class ConfirmUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Media
        fields = [
            "oss_object_key",
            "content_type",
            "object_id",
        ]

    def create(self, validated_data):
        return Media.objects.create(**validated_data)
