from rest_framework import serializers

from inventories.models import Batch
from users.serializers.vendor_serializer import VendorSerializer


class BatchSerializer(serializers.ModelSerializer):

    vendor_details = VendorSerializer(source="inventory.vendor", read_only=True)

    class Meta:
        model = Batch
        fields = "__all__"
