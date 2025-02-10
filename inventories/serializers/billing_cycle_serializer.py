from rest_framework import serializers
from inventories.models import BillingCycle


class BillingCycleSerializer(serializers.ModelSerializer):
    """
    Serializer for the Billing Cycle model.
    """

    class Meta:
        model = BillingCycle
        fields = "__all__"
