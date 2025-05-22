from rest_framework import serializers
from users.models import AssignedLeave
from users.serializers import LeaveTypeSerializer
from users.serializers.employee_serializer import EmployeeBasicSerializer


class AssignedLeaveSerializer(serializers.ModelSerializer):
    remaining_count = serializers.SerializerMethodField()
    unpaid_leaves = serializers.SerializerMethodField()

    class Meta:
        model = AssignedLeave
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["leave_type"] = LeaveTypeSerializer(instance.leave_type).data
        representation["employee"] = EmployeeBasicSerializer(instance.employee).data

        return representation

    def get_remaining_count(self, obj):
        remaining = obj.leave_type.count - obj.utilized_count
        return remaining if remaining > 0 else 0

    def get_unpaid_leaves(self, obj):
        remaining = obj.leave_type.count - obj.utilized_count
        return remaining if remaining < 0 else 0
