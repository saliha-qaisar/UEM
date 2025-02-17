from rest_framework import serializers
from inventories.models import ItemSubcategory


class ItemSubcategorySerializer(serializers.ModelSerializer):
    """
    Serializer for the ItemSubcategory model.
    """

    class Meta:
        model = ItemSubcategory
        fields = "__all__"
