from rest_framework import serializers
from inventories.models import (
    PurchaseOrder,
    OrderLineItem,
    ItemInstance,
    Inventory,
    Batch,
)
from inventories.enums import OrderStatus, ItemStatus
from inventories.serializers import OrderLineItemSerializer
from django.db import transaction


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """
    Serializer for the PurchaseOrder model.
    """

    line_items = OrderLineItemSerializer(many=True, required=False)
    total_amount = serializers.ReadOnlyField()

    class Meta:
        model = PurchaseOrder
        fields = "__all__"

    def handle_delivered_status(self, instance, line_items_data):
        """
        When a purchase order status is marked as delivered, this method is called to update
        the line items with the provided barcodes and warranties, and create a new batch with
        the given item, quantity, purchase price and selling price.

        :param instance: The PurchaseOrder instance.
        :param line_items_data: Dict of line items data to update the instance with.
        :return: None
        """
        line_items = instance.line_items.all()

        for line_item, updated_data in zip(line_items, line_items_data):
            barcode = updated_data.get("barcode", line_item.barcode)
            warranty = updated_data.get("warranty", line_item.warranty)
            receieved_quantity = updated_data.get(
                "receieved_quantity", line_item.receieved_quantity
            )
            markup = updated_data.get("markup", line_item.markup)

            if not barcode:
                raise ValueError(
                    f"Barcode is required for item {line_item.item.id} when delivered."
                )

            line_item.barcode = barcode
            line_item.warranty = warranty
            line_item.receieved_quantity = receieved_quantity

            line_item.save()

            inventory, _ = Inventory.objects.get_or_create(vendor=instance.vendor)

            batch = Batch.objects.create(
                item=line_item.item,
                batch_number=barcode,
                warranty=warranty,
                inventory=inventory,
                quantity=receieved_quantity,
                purchase_price=line_item.buying_price,
                markup=markup,
            )

            instances = [
                ItemInstance(
                    batch=batch,
                    status=ItemStatus.UNASSIGNED,
                )
                for _ in range(receieved_quantity)
            ]

            ItemInstance.objects.bulk_create(instances)

    def create(self, validated_data):
        """
        Creates a new PurchaseOrder instance and its related line items.

        :param validated_data: Dict of validated data from the serializer.
        :return: The created PurchaseOrder instance.
        """
        with transaction.atomic():
            line_items_data = validated_data.pop("line_items", [])
            purchase_order = PurchaseOrder.objects.create(**validated_data)

            for line_item_data in line_items_data:
                OrderLineItem.objects.create(
                    purchase_order=purchase_order, **line_item_data
                )

        return purchase_order

    def update(self, instance, validated_data):
        """
        Updates an existing PurchaseOrder instance with the provided validated data.

        If the order status is marked as DELIVERED and line items data is provided,
        it invokes `handle_delivered_status` to update the inventory and create item
        instances accordingly.

        :param instance: The existing PurchaseOrder instance to update.
        :param validated_data: Dict of validated data to update the instance with.
        :return: The updated PurchaseOrder instance.
        """
        line_items_data = validated_data.pop("line_items", None)

        instance = super().update(instance, validated_data)

        if validated_data.get("status") == OrderStatus.DELIVERED and line_items_data:
            self.handle_delivered_status(instance, line_items_data)

        return instance
