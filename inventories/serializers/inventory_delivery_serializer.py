from rest_framework import serializers

from inventories.models import InventoryDelivery, ItemAssignment
from inventories.serializers.inventory_request_serializer import (
    InventoryRequestSerializer,
)
from inventories.serializers.item_assignment_serializer import ItemAssignmentSerializer
from jobs.serializers.job_serializer import JobBasicSerializer
from users.serializers.employee_serializer import EmployeeBasicSerializer


class InventoryDeliverySerializer(serializers.ModelSerializer):
    assigned_items = serializers.SerializerMethodField()
    job = serializers.SerializerMethodField()
    requested_employee = serializers.SerializerMethodField()

    class Meta:
        model = InventoryDelivery
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["delivery_worker"] = EmployeeBasicSerializer(
            instance.delivery_worker
        ).data

        return representation

    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = InventoryDelivery(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance

    def get_assigned_items(self, obj):
        item_assignments = ItemAssignment.objects.filter(
            inventory_request=obj.inventory_request
        )
        return ItemAssignmentSerializer(item_assignments, many=True).data

    def get_job(self, obj):
        return JobBasicSerializer(obj.inventory_request.job).data

    def get_requested_employee(self, obj):
        return EmployeeBasicSerializer(obj.inventory_request.employee).data
