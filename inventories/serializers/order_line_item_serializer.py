from rest_framework import serializers
from inventories.models import OrderLineItem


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
            obj.ordered_quantity * obj.buying_price
            if obj.ordered_quantity and obj.buying_price
            else 0
        )
