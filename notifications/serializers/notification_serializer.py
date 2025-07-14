from rest_framework import serializers

from notifications.constants import coordinator_notification_type_images
from notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    icons = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "title",
            "message",
            "type",
            "icons",
            "created_at",
            "is_read",
            "data_id",
        ]

    def get_icons(self, obj):
        return coordinator_notification_type_images.get(
            obj.type,
            "https://meem-facility.oss-me-central-1.aliyuncs.com/meem-facility/attachments/31531745-2d15-4e61-a3ab-fc24850c2c20.png",
        )
