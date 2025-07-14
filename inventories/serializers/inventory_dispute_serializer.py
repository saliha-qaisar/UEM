from rest_framework import serializers

from inventories.models import InventoryDispute


class InventoryDisputeSerializer(serializers.ModelSerializer):
    """
    Serializer for the Inventory Dispute model.
    """

    class Meta:
        model = InventoryDispute
        fields = "__all__"
