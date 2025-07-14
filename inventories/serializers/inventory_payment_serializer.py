from rest_framework import serializers

from inventories.models import InventoryPayment


class InventoryPaymentSerializer(serializers.ModelSerializer):
    """
    Serializer for the Inventory Payment model.
    """

    class Meta:
        model = InventoryPayment
        fields = "__all__"

    def save(self, **kwargs):
        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)
