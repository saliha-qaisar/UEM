from rest_framework import serializers
from inventories.models import InventoryRequest
from inventories.serializers.inventory_request_item_serializer import (
    InventoryRequestItemSerializer,
)
from inventories.enums import DeliveryMode

from users.serializers import EmployeeBasicSerializer
from jobs.serializers.job_serializer import JobBasicSerializer


class InventoryRequestSerializer(serializers.ModelSerializer):

    inventory_request_items = InventoryRequestItemSerializer(many=True, required=False)
    delivery_worker = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InventoryRequest
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["employee"] = EmployeeBasicSerializer(instance.employee).data
        representation["job"] = JobBasicSerializer(instance.job).data
        return representation

    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = InventoryRequest(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance

    def get_delivery_worker(self, obj):
        if obj.delivery_mode == DeliveryMode.DELIVERY.value:
            delivery = obj.inventory_deliveries.all().first()
            if delivery:
                return EmployeeBasicSerializer(delivery.delivery_worker).data
            else:
                return None
        else:
            return None


class InventoryRequestForDisputeSerializer(serializers.ModelSerializer):

    inventory_request_items = InventoryRequestItemSerializer(many=True, required=False)
    delivery_worker = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InventoryRequest
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["employee"] = EmployeeBasicSerializer(instance.employee).data
        return representation

    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = InventoryRequest(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance

    def get_delivery_worker(self, obj):
        if obj.delivery_mode == DeliveryMode.DELIVERY.value:
            delivery = obj.inventory_deliveries.all().first()
            if delivery:
                return EmployeeBasicSerializer(delivery.delivery_worker).data
            else:
                return None
        else:
            return None
