from rest_framework import serializers
from users.models import AssignedLeave


class AssignedLeaveSerializer(serializers.ModelSerializer):
    remaining_count = serializers.SerializerMethodField()
    unpaid_leaves = serializers.SerializerMethodField()

    class Meta:
        model = AssignedLeave
        fields = "__all__"

    def get_remaining_count(self, obj):
        remaining = obj.leave_type.count - obj.utilized_count
        return remaining if remaining > 0 else 0

    def get_unpaid_leaves(self, obj):
        remaining = obj.leave_type.count - obj.utilized_count
        return remaining if remaining < 0 else 0
