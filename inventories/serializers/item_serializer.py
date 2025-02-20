from rest_framework import serializers
from inventories.models import Item, ItemInstance, Inventory
from inventories.enums import ItemStatus
from users.models.vendor import Vendor
from users.serializers import VendorSerializer
from django.db import transaction


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model.
    """

    vendor = serializers.IntegerField(write_only=True)
    image = serializers.ImageField(required=False)
    vendors = serializers.SerializerMethodField()

    class Meta:
        model = Item
        fields = "__all__"

    def get_vendors(self, obj):
        """
        Retrieve a list of vendors and their inventory quantities for this item.
        """
        inventories = Inventory.objects.filter(items__item=obj).distinct()

        vendors = []
        for inventory in inventories:
            item_instances_count = obj.instances.filter(
                inventory=inventory, status=ItemStatus.UNASSIGNED
            ).count()
            vendors.append(
                {
                    "detail": VendorSerializer(inventory.vendor).data,
                    "quantity": item_instances_count,
                }
            )

        return vendors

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
        Updates an existing item and adjusts its instances **only for the given vendor's inventory**.

        - If quantity increases, new instances are added for the vendor.
        - If quantity decreases, instances are removed **only from the vendor's inventory**.
        - Serial numbers are generated **based on the item**, not the inventory.
        - Updates the item's total quantity while excluding assigned instances.
        """

        vendor_id = validated_data.pop("vendor", None)
        if not vendor_id:
            raise serializers.ValidationError("Please specify a vendor.")

        try:
            vendor = Vendor.objects.get(id=vendor_id)
        except Vendor.DoesNotExist:
            raise serializers.ValidationError("Invalid vendor ID provided.")

        inventory, _ = Inventory.objects.get_or_create(vendor=vendor)

        vendor_current_quantity = instance.instances.filter(
            inventory=inventory, status=ItemStatus.UNASSIGNED
        ).count()

        new_quantity = validated_data.get("quantity", vendor_current_quantity)

        existing_serials = ItemInstance.objects.filter(item=instance).values_list(
            "serial_number", flat=True
        )
        existing_numbers = [
            int(serial.split("-")[-1])
            for serial in existing_serials
            if serial.split("-")[-1].isdigit()
        ]
        last_index = max(existing_numbers, default=-1) + 1

        if new_quantity > vendor_current_quantity:
            new_instances = [
                ItemInstance(
                    item=instance,
                    serial_number=f"{instance.barcode}-{last_index + i}",
                    status=ItemStatus.UNASSIGNED,
                    inventory=inventory,
                )
                for i in range(new_quantity - vendor_current_quantity)
            ]
            ItemInstance.objects.bulk_create(new_instances)

        elif new_quantity < vendor_current_quantity:
            remove_count = vendor_current_quantity - new_quantity

            unassigned_instances = instance.instances.filter(
                inventory=inventory, status=ItemStatus.UNASSIGNED
            ).order_by("id")[:remove_count]

            if unassigned_instances.count() < remove_count:
                raise serializers.ValidationError(
                    "Not enough unassigned instances in this vendor's inventory to delete."
                )

            ItemInstance.objects.filter(
                id__in=unassigned_instances.values_list("id", flat=True)
            ).delete()

        updated_total_quantity = instance.instances.filter(
            status=ItemStatus.UNASSIGNED
        ).count()
        validated_data["quantity"] = updated_total_quantity

        instance = super().update(instance, validated_data)
        return instance
