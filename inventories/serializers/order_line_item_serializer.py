from rest_framework import serializers
from inventories.models import OrderLineItem


class OrderLineItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Order Line Item model.
    """

    line_total = serializers.ReadOnlyField()

    class Meta:
        model = OrderLineItem
        fields = "__all__"
