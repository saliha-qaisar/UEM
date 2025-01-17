from rest_framework import serializers
from inventories.models import Item


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

    class Meta:
        model = Item
        fields = "__all__"
