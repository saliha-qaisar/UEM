from rest_framework import serializers
from inventories.models import Batch, Item, Inventory, ItemInstance, ItemCategory
from users.models import Vendor, Skill
from django.db import transaction
from inventories.enums import ItemStatus
from inventories.serializers import ItemSerializer
from users.serializers import VendorSerializer
from inventories.utils import parse_skill_set


class BatchSerializer(serializers.ModelSerializer):
    """
    Serializer for the Batch model.
    """

    item = serializers.IntegerField(required=False, write_only=True)
    item_details = ItemSerializer(source="item", read_only=True)
    name = serializers.CharField(required=False, write_only=True)
    category = serializers.IntegerField(required=False, write_only=True)
    barcode = serializers.CharField(required=False, write_only=True)
    skill_set = serializers.CharField(
        required=False, write_only=True, allow_null=True, allow_blank=True
    )
    image = serializers.ImageField(required=False, write_only=True)
    vendor = serializers.IntegerField(required=False, write_only=True)
    vendor_details = VendorSerializer(source="inventory.vendor", read_only=True)

    class Meta:
        model = Batch
        fields = "__all__"

    def create(self, validated_data):
        """
        Creates a new Batch instance, given validated data from the serializer.

        If an `item` field is present in the validated data, it is used to
        create a new Item instance. Otherwise, the `name`, `category`, `barcode`,
        `skill_set` and `image` fields are used to create a new Item instance
        before creating the Batch instance.

        :param validated_data: Dict of validated data from the serializer.
        :return: The created Batch instance.
        """
        try:
            with transaction.atomic():
                item = validated_data.pop("item", None)
                if item:
                    item = Item.objects.get(pk=item)
                else:
                    name = validated_data.pop("name", None)
                    category = validated_data.pop("category", None)
                    barcode = validated_data.pop("barcode", None)
                    image = validated_data.pop("image", None)
                    skill_set = validated_data.pop("skill_set", None)
                    skill_set = parse_skill_set(skill_set) if skill_set else []

                    item_category = ItemCategory.objects.get(id=category)
                    item = Item.objects.create(
                        name=name, category=item_category, barcode=barcode, image=image
                    )

                    if skill_set:
                        item.skill_set.set(skill_set)

                quantity = validated_data.get('quantity', 0)
                vendor_id = validated_data.pop("vendor", None)

                vendor = Vendor.objects.get(pk=vendor_id)
                inventory, _ = Inventory.objects.get_or_create(vendor=vendor)

                validated_data["inventory"] = inventory
                validated_data["item"] = item

                batch = super().create(validated_data)

                instances = [
                    ItemInstance(
                        batch=batch,
                        status=ItemStatus.UNASSIGNED,
                    )
                    for _ in range(quantity)
                ]

                ItemInstance.objects.bulk_create(instances)

                return batch
        except Exception as e:
            raise serializers.ValidationError({"error": str(e)})

    def update(self, instance, validated_data):
        """
        Updates an existing Batch instance with the provided validated data.

        Adjusts the number of ItemInstances associated with the Batch based on the
        `quantity` specified in the validated data. If the new quantity is greater
        than the current quantity of UNASSIGNED ItemInstances, new instances are
        created. If the new quantity is less, the excess UNASSIGNED instances are
        removed. Ensures that the removal does not result in a negative number of
        instances.

        :param instance: The existing Batch instance to update.
        :param validated_data: Dict of validated data to update the instance with.
        :return: The updated Batch instance.

        :raises ValidationError: If there are not enough UNASSIGNED instances to
        reduce the quantity as requested.
        """

        batch_id = instance.id

        batch_current_quantity = instance.instances.filter(
            batch=batch_id, status=ItemStatus.UNASSIGNED
        ).count()

        new_quantity = validated_data.get("quantity", batch_current_quantity)

        if new_quantity > batch_current_quantity:
            new_instances = [
                ItemInstance(
                    status=ItemStatus.UNASSIGNED,
                    batch=instance,
                )
                for _ in range(new_quantity - batch_current_quantity)
            ]
            ItemInstance.objects.bulk_create(new_instances)

        elif new_quantity < batch_current_quantity:
            remove_count = batch_current_quantity - new_quantity

            unassigned_instances = instance.instances.filter(
                batch=instance, status=ItemStatus.UNASSIGNED
            ).order_by("id")[:remove_count]

            if unassigned_instances.count() < remove_count:
                raise serializers.ValidationError(
                    "Not enough unassigned instances in this vendor's inventory to delete."
                )

            ItemInstance.objects.filter(
                id__in=unassigned_instances.values_list("id", flat=True)
            ).delete()

        updated_total_quantity = instance.instances.filter(
            batch=instance, status=ItemStatus.UNASSIGNED
        ).count()
        validated_data["quantity"] = updated_total_quantity

        skill_set = validated_data.pop("skill_set", None)

        instance = super().update(instance, validated_data)

        skill_set = parse_skill_set(skill_set) if skill_set else []
        if skill_set:
            skills = Skill.objects.filter(id__in=skill_set)
            instance.skill_set.set(skills)
        return instance
