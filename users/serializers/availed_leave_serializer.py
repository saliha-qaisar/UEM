from rest_framework import serializers

from jobs.serializers import MediaSerializer
from users.models import AvailedLeave
from users.serializers import AssignedLeaveSerializer


class AvailedLeaveSerializer(serializers.ModelSerializer):
    attachments = MediaSerializer(required=False, allow_null=True, many=True)

    class Meta:
        model = AvailedLeave
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["assigned_leave"] = AssignedLeaveSerializer(
            instance.assigned_leave
        ).data
        return representation
