from rest_framework import serializers

from inventories.models import ItemInstance


class ItemInstanceSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item Instance model.
    """

    class Meta:
        model = ItemInstance
        fields = "__all__"
