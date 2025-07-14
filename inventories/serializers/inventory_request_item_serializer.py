from rest_framework import serializers

from inventories.models import InventoryRequestItem
from inventories.serializers.item_serializer import ItemBasicSerializer


class InventoryRequestItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = InventoryRequestItem
        fields = [
            "item",
            "quantity",
            "accepted_quantity",
            "status",
            "sale_price",
            "approved_by",
            "inventory_request",
        ]
        extra_kwargs = {"inventory_request": {"write_only": True}}

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["item"] = ItemBasicSerializer(instance.item).data
        return representation

    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = InventoryRequestItem(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance
