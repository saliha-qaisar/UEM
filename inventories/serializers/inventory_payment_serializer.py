from rest_framework import serializers
from inventories.models import InventoryPayment


class InventoryPaymentSerializer(serializers.ModelSerializer):
    """
    Serializer for the Inventory Payment model.
    """

    class Meta:
        model = InventoryPayment
        fields = "__all__"
