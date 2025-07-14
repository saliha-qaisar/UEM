from rest_framework import serializers

from inventories.models import ReturnOrder


class ReturnOrderSerializer(serializers.ModelSerializer):
    """
    Serializer for the Return order model.
    """

    class Meta:
        model = ReturnOrder
        fields = "__all__"
