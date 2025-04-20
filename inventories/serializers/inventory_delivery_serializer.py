from rest_framework import serializers
from inventories.serializers.inventory_request_serializer import (
    InventoryRequestSerializer,
)
from inventories.models import InventoryDelivery

from users.serializers import EmployeeBasicSerializer
from jobs.serializers.job_serializer import JobBasicSerializer


class InventoryDeliverySerializer(serializers.ModelSerializer):

    class Meta:
        model = InventoryDelivery
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["delivery_worker"] = EmployeeBasicSerializer(
            instance.delivery_worker
        ).data
        representation["inventory_request"] = InventoryRequestSerializer(
            instance.inventory_request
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
