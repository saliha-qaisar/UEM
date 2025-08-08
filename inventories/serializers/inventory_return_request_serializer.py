from rest_framework import serializers

from inventories.models import InventoryReturnRequest
from inventories.serializers.item_assignment_serializer import ItemAssignmentSerializer
from users.serializers.employee_serializer import EmployeeBasicSerializer


class InventoryReturnRequestSerializer(serializers.ModelSerializer):
    employee = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InventoryReturnRequest
        fields = "__all__"

    def get_employee(self, obj):
        item_assignment = getattr(obj, "item_assignment", None)
        if (
            item_assignment
            and item_assignment.inventory_request
            and item_assignment.inventory_request.employee
        ):
            return EmployeeBasicSerializer(
                item_assignment.inventory_request.employee
            ).data
        return None

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["item_assignment"] = ItemAssignmentSerializer(
            instance.item_assignment
        ).data
        return representation

    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = InventoryReturnRequest(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance
