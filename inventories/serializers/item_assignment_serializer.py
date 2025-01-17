from rest_framework import serializers
from inventories.models import ItemAssignment


class ItemAssignmentSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item Assignment model.
    """

    class Meta:
        model = ItemAssignment
        fields = "__all__"
