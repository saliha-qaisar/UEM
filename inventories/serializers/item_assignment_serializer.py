from rest_framework import serializers

from inventories.enums import ItemStatus
from inventories.models import ItemAssignment
from inventories.serializers.inventory_request_serializer import (
    InventoryRequestSerializer,
)


class ItemAssignmentSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item Assignment model.

    """

    barcode = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    job_id = serializers.SerializerMethodField()
    job_date = serializers.SerializerMethodField()
    job_start_time = serializers.SerializerMethodField()
    item_name = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    def get_price(self, obj):
        return obj.inventory_request.inventory_request_items.get(
            item=obj.item_instance.batch.item
        ).sale_price

    def get_barcode(self, obj):
        return obj.item_instance.batch.batch_number

    def get_job_id(self, obj):
        return obj.inventory_request.job.id

    def get_job_date(self, obj):
        return obj.inventory_request.job.booking.date

    def get_job_start_time(self, obj):
        return obj.inventory_request.job.booking.start_time

    def get_item_name(self, obj):
        return obj.item_instance.batch.item.name

    def get_image(self, obj):
        return obj.item_instance.batch.item.image

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["inventory_request"] = InventoryRequestSerializer(
            instance.inventory_request
        ).data
        return representation

    class Meta:
        model = ItemAssignment
        fields = "__all__"

    # def create(self, validated_data):
    #     """
    #     Creates an item assignment instance and updates the item's quantity accordingly.

    #     If the item assignment is being made by a system, the item's status is set to UNASSIGNED.
    #     If the item assignment is being made by a coordinator, the item's status is set to ASSIGNED.

    #     The item's quantity is decremented if the item assignment is being made by a coordinator,
    #     and incremented if the item assignment is being made by a system.

    #     Args:
    #         validated_data (dict): Data to use when creating the item assignment.

    #     Returns:
    #         ItemAssignment: The created item assignment.

    #     Raises:
    #         ValidationError: If the item quantity becomes negative.
    #     """
    #     item_instance = validated_data.get("item_instance")
    #     previous_status = item_instance.status

    #     item_instance.status = (
    #         ItemStatus.UNASSIGNED
    #         if validated_data.get("is_system")
    #         else ItemStatus.ASSIGNED
    #     )

    #     if (
    #         previous_status == ItemStatus.UNASSIGNED
    #         and item_instance.status == ItemStatus.ASSIGNED
    #     ):
    #         item_instance.batch.quantity -= 1
    #     elif (
    #         previous_status == ItemStatus.ASSIGNED
    #         and item_instance.status == ItemStatus.UNASSIGNED
    #     ):
    #         item_instance.batch.quantity += 1

    #     if item_instance.batch.quantity < 0:
    #         raise serializers.ValidationError("Item quantity cannot be negative.")

    #     item_instance.batch.save()
    #     item_instance.save()

    #     return super().create(validated_data)
    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = ItemAssignment(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance


class ItemAssignmentRequestSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item Assignment model.
    """

    class Meta:
        model = ItemAssignment
        fields = "__all__"

    def save(self, **kwargs):

        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = ItemAssignment(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance
