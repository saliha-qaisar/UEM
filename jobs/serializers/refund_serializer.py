from rest_framework import serializers
from jobs.models import Refund
from inventories.models.item_assignment import ItemAssignment
from jobs.models import JobAddsOnRequest
from jobs.enums import AddsOnType

from rest_framework import serializers
from inventories.models.item_assignment import ItemAssignment
from inventories.models.inventory_invoice import InventoryInvoice
from inventories.models.inventory_payment import InventoryPayment


class RefundableItemSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    charge_id = serializers.SerializerMethodField()
    per_unit_price = serializers.SerializerMethodField()
    barcode = serializers.SerializerMethodField()
    refundable_amount = serializers.SerializerMethodField()

    class Meta:
        model = ItemAssignment
        fields = [
            "id",
            "name",
            "barcode",
            "charge_id",
            "per_unit_price",
            "refundable_amount",
            "status",
        ]

    def get_name(self, obj):
        return f"{obj.item_instance.batch.item.name}"

    def get_barcode(self, obj):
        return f"{obj.item_instance.batch.item.barcode}"

    def get_charge_id(self, obj):
        invoice = getattr(obj.item_instance.batch, "inventory_invoice", None)
        if invoice:
            payment = InventoryPayment.objects.filter(inventory_invoice=invoice).first()
            if payment:
                return payment.id
        return None

    def get_per_unit_price(self, obj):

        invoice = getattr(obj.item_instance.batch, "inventory_invoice", None)
        batch = obj.item_instance.batch

        if invoice and getattr(batch, "quantity", None):
            return round(invoice.amount_due / batch.quantity, 2)

        return batch.item.get_price()

    def get_refundable_amount(self, obj):

        unused_qty = getattr(
            obj, "unused_quantity", 1
        )  # adjust if unused_quantity is tracked
        per_unit = self.get_per_unit_price(obj)
        return round(unused_qty * per_unit, 2)
