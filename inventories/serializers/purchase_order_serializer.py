from rest_framework import serializers
from inventories.models import (
    PurchaseOrder,
    OrderLineItem,
    Inventory,
    Batch,
    Vendor,
    Item,
    ItemInstance,
    InventoryInvoice,
)
from inventories.enums import OrderStatus, ItemStatus
from inventories.serializers import OrderLineItemSerializer
from django.db import transaction
from users.serializers import VendorSerializer
from datetime import date


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """Serializer for purchase order with updated status mapping and vendor details."""

    line_items = OrderLineItemSerializer(many=True, required=False)

    class Meta:
        model = PurchaseOrder
        fields = "__all__"

    def to_representation(self, instance):
        """Customize API response format."""
        representation = super().to_representation(instance)

        representation["vendor"] = (
            VendorSerializer(instance.vendor).data if instance.vendor else None
        )

        return representation

    def handle_delivered_status(self, instance, line_items_data):
        """Handle status update when the order is delivered."""
        line_items = instance.line_items.all()

        for line_item, updated_data in zip(line_items, line_items_data):
            barcode = updated_data.get("barcode", line_item.barcode)
            warranty = updated_data.get("warranty", line_item.warranty)
            receieved_quantity = updated_data.get(
                "receieved_quantity", line_item.receieved_quantity
            )
            markup = updated_data.get("markup", line_item.markup)
            if receieved_quantity > line_item.ordered_quantity:
                raise ValueError(
                    f"Recieved Quantity can not be greater than ordered quantity."
                )

            if not barcode:
                raise ValueError(
                    f"Barcode is required for item {line_item.item.id} when delivered."
                )

            line_item.barcode = barcode
            line_item.warranty = warranty
            line_item.receieved_quantity = receieved_quantity
            line_item.save()
            inventory, _ = Inventory.objects.get_or_create(vendor=instance.vendor)

            batch, created = Batch.objects.get_or_create(
                item=line_item.item,
                batch_number=barcode,
                defaults={
                    "warranty": warranty,
                    "inventory": inventory,
                    "quantity": receieved_quantity,
                    "purchase_price": line_item.buying_price,
                    "markup": markup,
                },
            )

            instances = [
                ItemInstance(batch=batch, status=ItemStatus.UNASSIGNED)
                for _ in range(receieved_quantity)
            ]
            ItemInstance.objects.bulk_create(instances)

    def create(self, validated_data):
        """Create a new PurchaseOrder and its line items."""
        with transaction.atomic():
            try:
                validated_data.pop("status", None)
                line_items_data = validated_data.pop("line_items", [])
                purchase_order = PurchaseOrder.objects.create(**validated_data)

                for line_item_data in line_items_data:
                    OrderLineItem.objects.create(
                        purchase_order=purchase_order, **line_item_data
                    )
                InventoryInvoice.objects.create(
                    purchase_order=purchase_order,
                    invoice_date=date.today(),
                    amount_due=purchase_order.total_amount,
                )

                return purchase_order
            except Exception as e:
                transaction.set_rollback(True)
                raise serializers.ValidationError(str(e))

    def update(self, instance, validated_data):
        """Update an existing PurchaseOrder."""
        line_items_data = validated_data.pop("line_items", None)
        status = validated_data.get("status", None)

        instance = super().update(instance, validated_data)

        if (
            instance.status == OrderStatus.Received
            or instance.status == OrderStatus.Partially_Received
        ) and line_items_data:
            self.handle_delivered_status(instance, line_items_data)

        return instance
