from rest_framework import serializers
from inventories.models import Item, ItemInstance
from uuid import uuid4


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

    serial_numbers = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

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
