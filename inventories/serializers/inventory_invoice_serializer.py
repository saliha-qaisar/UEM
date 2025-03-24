from rest_framework import serializers
from inventories.models import InventoryInvoice


class InventoryInvoiceSerializer(serializers.ModelSerializer):
    """
    Serializer for the Inventory Invoice model.
    """

    class Meta:
        model = InventoryInvoice
        fields = "__all__"

    def to_representation(self, instance):
        from inventories.serializers import PurchaseOrderSerializer

        representation = super().to_representation(instance)
        representation["purchase_order"] = PurchaseOrderSerializer(
            instance.purchase_order
        ).data
        return representation
