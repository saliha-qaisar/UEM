from rest_framework import serializers
from inventories.models import OrderLineItem
from inventories.serializers.item_serializer import ItemSerializer


class OrderLineItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Order Line Item model.
    """

    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderLineItem
        fields = "__all__"

    def get_line_total(self, obj):
        return (
            obj.receieved_quantity * obj.buying_price
            if obj.receieved_quantity and obj.buying_price
            else 0
        )

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["item"] = ItemSerializer(instance.item).data
        return representation
