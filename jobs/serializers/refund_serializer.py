from rest_framework import serializers
from jobs.models import Refund
from inventories.models.item_assignment import ItemAssignment
from jobs.models import JobAddsOnRequest
from jobs.enums import AddsOnType


class RefundableItemSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    charge_id = serializers.SerializerMethodField()
    per_unit_price = serializers.DecimalField(
        source="item_instance.batch.item.unit_price",
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = ItemAssignment
        fields = ["id", "name", "charge_id", "per_unit_price", "status"]

    def get_name(self, obj):
        return f"{obj.item_instance.batch.item.name} (Bar code: {obj.item_instance.bar_code})"

    def get_charge_id(self, obj):
        return obj.item_instance.batch.code
