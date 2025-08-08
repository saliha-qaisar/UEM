from datetime import date

from django.db import transaction
from django.db.models import ExpressionWrapper, F, FloatField, Sum
from rest_framework import serializers

from inventories.enums import ItemStatus, OrderStatus
from inventories.enums.payment_status import PaymentStatus
from inventories.models import (
    Batch,
    Inventory,
    InventoryInvoice,
    Item,
    ItemInstance,
    OrderLineItem,
    PurchaseOrder,
    Vendor,
)
from inventories.serializers import OrderLineItemSerializer
from users.serializers.vendor_serializer import VendorSerializer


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
            received_quantity = updated_data.get(
                "received_quantity", line_item.received_quantity
            )
            markup = updated_data.get("markup", line_item.markup)
            if received_quantity > line_item.ordered_quantity:
                raise ValueError(
                    f"Received Quantity can not be greater than ordered quantity."
                )

            if not barcode:
                raise ValueError(
                    f"Barcode is required for item {line_item.item.id} when delivered."
                )
            cumulative_received_quantity = (
                line_item.received_quantity + received_quantity
            )

            if cumulative_received_quantity > line_item.ordered_quantity:
                raise ValueError(
                    f"Received Quantity can not be greater than ordered quantity."
                )

            previous_barcode = line_item.barcode

            line_item.barcode = barcode
            line_item.warranty = warranty
            line_item.received_quantity = (
                line_item.received_quantity + received_quantity
            )
            line_item.markup = markup
            line_item.total_amount = (
                line_item.received_quantity * line_item.buying_price
            )
            line_item.save()
            inventory, _ = Inventory.objects.get_or_create(vendor=instance.vendor)

            batch = Batch.objects.filter(
                item=line_item.item,
                batch_number=previous_barcode,
            ).first()
            if not batch:
                batch = Batch.objects.create(
                    item=line_item.item,
                    batch_number=barcode,
                    warranty=warranty,
                    inventory=inventory,
                    quantity=received_quantity,
                    purchase_price=line_item.buying_price,
                    markup=markup,
                )
            else:
                batch.batch_number = barcode
                batch.warranty = warranty
                batch.quantity += received_quantity
                batch.purchase_price = line_item.buying_price
                batch.markup = markup
                batch.save()

            instances = [
                ItemInstance(batch=batch, status=ItemStatus.UNASSIGNED)
                for _ in range(received_quantity)
            ]
            ItemInstance.objects.bulk_create(instances)

    def create(self, validated_data):
        """Create a new PurchaseOrder and its line items."""
        with transaction.atomic():
            try:

                validated_data.pop("status", None)
                line_items_data = validated_data.pop("line_items", [])
                vendor = validated_data.get("vendor", None)
                if not vendor:
                    raise Exception("Vendor is required.")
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

        if instance.status == OrderStatus.Cancelled:
            invoice = InventoryInvoice.objects.filter(
                purchase_order=instance,
            ).first()
            invoice.payment_status = PaymentStatus.CANCELLED
            invoice.save()

        if (
            instance.status == OrderStatus.Received
            or instance.status == OrderStatus.Partially_Received
        ) and line_items_data:
            self.handle_delivered_status(instance, line_items_data)

        if validated_data.get("complete_purchase_order", None) == True:
            purchase_order = instance
            purchase_order.total_amount = (
                instance.line_items.aggregate(
                    total_amount=Sum(
                        ExpressionWrapper(
                            F("received_quantity") * F("buying_price"),
                            output_field=FloatField(),
                        )
                    )
                )["total_amount"]
                or 0.0
            )
            purchase_order.save()

            invoice = InventoryInvoice.objects.get(
                purchase_order=instance,
            )
            invoice.amount_due = purchase_order.total_amount
            invoice.save()

        return instance
