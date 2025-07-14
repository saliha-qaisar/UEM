from rest_framework import serializers

from inventories.models import ReturnOrderInvoice


class ReturnOrderInvoiceSerializer(serializers.ModelSerializer):
    """
    Serializer for the Return order invoice model.
    """

    class Meta:
        model = ReturnOrderInvoice
        fields = "__all__"
