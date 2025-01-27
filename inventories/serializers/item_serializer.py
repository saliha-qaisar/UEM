from rest_framework import serializers
from inventories.models import Item, ItemInstance, SoftDeleteRequest
from inventories.enums import SoftDeleteStatus, ItemStatus


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

    serial_numbers = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )
    soft_delete_reason = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Item
        fields = "__all__"

    def create(self, validated_data):
        """
        Creates an item and its instances.

        Args:
            validated_data (dict): Data to use when creating the item.

        Returns:
            Item: The created item.
        """
        quantity = validated_data.get('quantity', 0)
        if (
            quantity > 0
            and validated_data.get('inventory')
            and validated_data.get('serial_numbers')
            and len(validated_data.get('serial_numbers')) > 0
        ):
            if quantity != len(validated_data.get('serial_numbers')):
                raise serializers.ValidationError(
                    "The number of serial numbers must match the quantity."
                )

            serial_numbers = validated_data.pop('serial_numbers')
            item = super().create(validated_data)

            instances = [
                ItemInstance(
                    serial_number=serial_numbers[_],
                    item=item,
                )
                for _ in range(quantity)
            ]

            ItemInstance.objects.bulk_create(instances)
        else:
            validated_data['quantity'] = 0
            item = super().create(validated_data)
        return item

    def update(self, instance, validated_data):
        """
        Updates an existing item and handles the logic for soft deleting its instances.

        If the new quantity is less than the current quantity, then the difference
        is soft deleted. The items to be soft deleted must be unassigned and not
        have any assignments. If there are not enough unassigned items to soft
        delete, then a validation error is raised.

        Args:
            instance (Item): The item instance to update.
            validated_data (dict): The validated data to use when updating the item.

        Returns:
            Item: The updated item instance.
        """
        new_quantity = validated_data.get('quantity', instance.quantity)
        current_quantity = instance.quantity
        if new_quantity < current_quantity:
            reason = validated_data.pop('soft_delete_reason', None)
            if not reason:
                raise serializers.ValidationError(
                    "A 'soft_delete_reason' is required for soft deletion."
                )

            unassigned_instances = instance.instances.filter(
                status=ItemStatus.UNASSIGNED,
                assigned_items__isnull=True,
            ).exclude(soft_delete_requests__status=SoftDeleteStatus.APPROVED)[
                : current_quantity - new_quantity
            ]

            if unassigned_instances.count() < (current_quantity - new_quantity):
                raise serializers.ValidationError(
                    "Not enough unassigned instances to soft delete."
                )

            soft_delete_requests = [
                SoftDeleteRequest(
                    item_instance=instance,
                    reason=reason,
                    status=SoftDeleteStatus.PENDING,
                )
                for instance in unassigned_instances
            ]

            SoftDeleteRequest.objects.bulk_create(soft_delete_requests)
            validated_data.pop('quantity', None)

        return super().update(instance, validated_data)
