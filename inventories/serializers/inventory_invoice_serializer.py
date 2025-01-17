from rest_framework import serializers
from inventories.models import InventoryInvoice


class InventoryInvoiceSerializer(serializers.ModelSerializer):
    """
    Serializer for the Inventory Invoice model.
    """

    class Meta:
        model = InventoryInvoice
        fields = "__all__"
