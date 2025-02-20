from rest_framework import serializers
from inventories.models import Item, ItemInstance, Inventory
from inventories.enums import ItemStatus
from django.db import transaction


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

    vendor = serializers.IntegerField(write_only=True)
    image = serializers.ImageField(required=False)

    class Meta:
        model = Item
        fields = "__all__"

    def create(self, validated_data):
        """
        Creates an Item and generates ItemInstance records with unique serial numbers.

        Serial numbers follow the pattern: {barcode}-{item_number}.
        If an inventory (vendor) is provided, instances are assigned to it.
        """
        quantity = validated_data.get('quantity', 0)
        vendor = validated_data.pop("vendor", None)

        with transaction.atomic():
            item = super().create(validated_data)
            inventory, _ = Inventory.objects.get_or_create(vendor=vendor)
            instances = [
                ItemInstance(
                    item=item,
                    serial_number=f"{item.barcode}-{i}",
                    status=ItemStatus.UNASSIGNED,
                    inventory=inventory,
                )
                for i in range(quantity)
            ]

            ItemInstance.objects.bulk_create(instances)

        return item

    def update(self, instance, validated_data):
        """
        Updates an existing item and handles the logic for adjusting its instances.

        - If quantity increases, new instances are added with correct serial numbers.
        - If a vendor is provided, instances are assigned to its inventory.
        - If no vendor is provided, assigns instances to an existing inventory from the item’s instances.
        """

        new_quantity = validated_data.get("quantity", instance.quantity)
        current_quantity = instance.quantity
        vendor = validated_data.pop("vendor", None)

        if vendor:
            inventory = Inventory.objects.get(vendor=vendor)
        else:
            raise serializers.ValidationError("Please add vendor")

        if new_quantity > current_quantity:
            existing_serials = instance.instances.values_list(
                "serial_number", flat=True
            )
            existing_numbers = [
                int(serial.split("-")[-1])
                for serial in existing_serials
                if serial.split("-")[-1].isdigit()
            ]
            last_index = max(existing_numbers, default=-1) + 1
            new_instances = [
                ItemInstance(
                    item=instance,
                    serial_number=f"{instance.barcode}-{last_index + i}",
                    status=ItemStatus.UNASSIGNED,
                    inventory=inventory if inventory else None,
                )
                for i in range(new_quantity - current_quantity)
            ]
            ItemInstance.objects.bulk_create(new_instances)

        elif new_quantity < current_quantity:

            unassigned_instances = instance.instances.filter(
                status=ItemStatus.UNASSIGNED
            )[: current_quantity - new_quantity]

            if unassigned_instances.count() < (current_quantity - new_quantity):
                raise serializers.ValidationError(
                    "Not enough unassigned instances to soft delete."
                )

            for item_instance in unassigned_instances:
                item_instance.delete()

        return super().update(instance, validated_data)
