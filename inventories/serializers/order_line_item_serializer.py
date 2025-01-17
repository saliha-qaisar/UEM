from rest_framework import serializers
from inventories.models import OrderLineItem


class OrderLineItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Order Line Item model.
    """

    class Meta:
        model = OrderLineItemrde
        fields = "__all__"
