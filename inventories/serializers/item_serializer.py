from rest_framework import serializers
from inventories.models import Item, ItemDeleteRequest
from inventories.enums import ItemStatus, RequestStatus


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

    soft_delete_reason = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Item
        fields = "__all__"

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
            ).exclude(soft_delete_requests__status=RequestStatus.APPROVED)[
                : current_quantity - new_quantity
            ]

            if unassigned_instances.count() < (current_quantity - new_quantity):
                raise serializers.ValidationError(
                    "Not enough unassigned instances to soft delete."
                )

            soft_delete_requests = [
                ItemDeleteRequest(
                    item_instance=instance,
                    reason=reason,
                    status=RequestStatus.PENDING,
                )
                for instance in unassigned_instances
            ]

            ItemDeleteRequest.objects.bulk_create(soft_delete_requests)
            validated_data.pop('quantity', None)

        return super().update(instance, validated_data)
