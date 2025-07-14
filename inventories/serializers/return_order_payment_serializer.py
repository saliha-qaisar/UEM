from rest_framework import serializers

from inventories.models import ReturnOrderPayment


class ReturnOrderPaymentSerializer(serializers.ModelSerializer):
    """
    Serializer for the Return order payment model.
    """

    class Meta:
        model = ReturnOrderPayment
        fields = "__all__"
