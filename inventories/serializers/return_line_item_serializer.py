from rest_framework import serializers

from inventories.models import ReturnLineItem


class ReturnLineItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Return Line item model.
    """

    class Meta:
        model = ReturnLineItem
        fields = "__all__"
