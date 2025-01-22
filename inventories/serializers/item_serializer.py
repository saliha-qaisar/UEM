from rest_framework import serializers
from inventories.models import Item, ItemInstance
from uuid import uuid4


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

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
        units = validated_data.get('units', 0)
        item = super().create(validated_data)

        instances = [
            ItemInstance(
                serial_number=str(uuid4()),
                item=item,
            )
            for _ in range(units)
        ]

        ItemInstance.objects.bulk_create(instances)

        return item
