from rest_framework import serializers

from inventories.models import ItemCategory


class ItemCategorySerializer(serializers.ModelSerializer):
    """
    Serializer for the ItemCategory model.
    """

    class Meta:
        model = ItemCategory
        fields = ["id", "name", "description"]
