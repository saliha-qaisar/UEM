from rest_framework import serializers

from inventories.models import Inventory


class InventorySerializer(serializers.ModelSerializer):
    """
    Serializer for the Inventory model.
    """

    class Meta:
        model = Inventory
        fields = "__all__"
