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
            "media_type",
        ]
        read_only_fields = ["metadata", "upload_at", "upload_by"]

    @staticmethod
    def get_media_by_category(instance, category):
        from django.contrib.contenttypes.models import ContentType

        media_qs = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(instance),
            object_id=instance.id,
            media_type=category,
        )
        return MediaSerializer(media_qs, many=True).data


class MediaBasicSerializer(serializers.ModelSerializer):
    media_url = serializers.SerializerMethodField()

    class Meta:
        model = Media
        fields = [
            "id",
            "media_url",
            "upload_at",
            "upload_by",
            "media_type",
        ]
        read_only_fields = ["upload_at", "upload_by"]

    def get_media_url(self, obj):
        return obj.oss_object_key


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
