from rest_framework import serializers
from inventories.models import PurchaseOrder, OrderLineItem, ItemInstance, Inventory
from inventories.enums import OrderStatus
from inventories.serializers import OrderLineItemSerializer


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """
    Serializer for the PurchaseOrder model.
    """

    line_items = OrderLineItemSerializer(many=True, required=False)
    total_amount = serializers.ReadOnlyField()

    class Meta:
        model = PurchaseOrder
        fields = "__all__"

    def validate_line_items(self, value):
        """
        Validates that all serial numbers in line items are unique across the request.
        """
        all_serial_numbers = []
        for line_item in value:
            all_serial_numbers.extend(line_item.get('serial_numbers', []))

        if len(all_serial_numbers) != len(set(all_serial_numbers)):
            raise serializers.ValidationError(
                "Duplicate serial numbers found in the request."
            )

        return value

    def handle_delivered_status(self, instance):
        """
        Handles the logic for updating inventory and creating item instances
        when the order status is marked as DELIVERED.
        """
        line_items = instance.line_items.all()

        for line_item in line_items:
            item = line_item.item
            if not item.inventory:
                inventory, _ = Inventory.objects.get_or_create(vendor=instance.vendor)
                item.inventory = inventory

            item.quantity += line_item.quantity
            item.save()

            instances = [
                ItemInstance(
                    item=item,
                    serial_number=line_item.serial_numbers[i],
                    warranty=line_item.warranty[i],
                )
                for i in range(line_item.quantity)
            ]
            ItemInstance.objects.bulk_create(instances)

    def create(self, validated_data):
        """
        Creates a new PurchaseOrder instance and its related line items.

        :param validated_data: Dict of validated data from the serializer.
        :return: The created PurchaseOrder instance.
        """
        line_items_data = validated_data.pop('line_items', [])
        purchase_order = PurchaseOrder.objects.create(**validated_data)

        for line_item_data in line_items_data:
            OrderLineItem.objects.create(
                purchase_order=purchase_order, **line_item_data
            )

        if validated_data.get('status') == OrderStatus.DELIVERED:
            self.handle_delivered_status(purchase_order)

        return purchase_order

    def update(self, instance, validated_data):
        """
        Updates an existing PurchaseOrder instance with the provided validated data.

        Removes line items from the validated data and handles the delivered status
        by updating item quantities and creating item instances as needed.

        :param instance: The existing PurchaseOrder instance to update.
        :param validated_data: Dict of validated data to update the instance with.
        :return: The updated PurchaseOrder instance.
        """

        validated_data.pop('line_items', None)

        if validated_data.get('status') == OrderStatus.DELIVERED:
            self.handle_delivered_status(instance)

        instance = super().update(instance, validated_data)
        return instance
