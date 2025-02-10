from rest_framework import serializers
from inventories.models import VendorBillingHistory


class VendorBillingHistorySerializer(serializers.ModelSerializer):
    """
    Serializer for the VendorBillingHistory model.
    """

    class Meta:
        model = VendorBillingHistory
        fields = "__all__"
