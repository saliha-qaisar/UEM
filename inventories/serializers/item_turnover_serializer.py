from rest_framework import serializers
from inventories.models import ItemTurnover


class ItemTurnoverSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item Turnover model.
    """

    class Meta:
        model = ItemTurnover
        fields = "__all__"
