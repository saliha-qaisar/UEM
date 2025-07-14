from rest_framework import serializers

from inventories.models import Procurement


class ProcurementSerializer(serializers.ModelSerializer):
    """
    Serializer for the Procurement model.
    """

    class Meta:
        model = Procurement
        fields = "__all__"
