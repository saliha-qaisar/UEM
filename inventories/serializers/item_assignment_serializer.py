from rest_framework import serializers
from inventories.models import ItemAssignment
from inventories.enums import ItemStatus


class ItemAssignmentSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item Assignment model.
    """

    class Meta:
        model = ItemAssignment
        fields = "__all__"

    def create(self, validated_data):
        """
        Creates an item assignment instance and updates the item's quantity accordingly.

        If the item assignment is being made by a system, the item's status is set to UNASSIGNED.
        If the item assignment is being made by a coordinator, the item's status is set to ASSIGNED.

        The item's quantity is decremented if the item assignment is being made by a coordinator,
        and incremented if the item assignment is being made by a system.

        Args:
            validated_data (dict): Data to use when creating the item assignment.

        Returns:
            ItemAssignment: The created item assignment.

        Raises:
            ValidationError: If the item quantity becomes negative.
        """
        item_instance = validated_data.get("item_instance")
        previous_status = item_instance.status

        item_instance.status = (
            ItemStatus.UNASSIGNED
            if validated_data.get("is_system")
            else ItemStatus.ASSIGNED
        )

        if (
            previous_status == ItemStatus.UNASSIGNED
            and item_instance.status == ItemStatus.ASSIGNED
        ):
            item_instance.batch.quantity -= 1
        elif (
            previous_status == ItemStatus.ASSIGNED
            and item_instance.status == ItemStatus.UNASSIGNED
        ):
            item_instance.batch.quantity += 1

        if item_instance.batch.quantity < 0:
            raise serializers.ValidationError("Item quantity cannot be negative.")

        item_instance.batch.save()
        item_instance.save()

        return super().create(validated_data)
