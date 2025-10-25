from rest_framework import serializers
from rest_framework.serializers import SerializerMethodField
from jobs.models import Refund, RefundItem, RefundItemInstance
from jobs.enums import RefundItemType, RefundReason
from jobs.utils import (
    get_refund_total_refund_amount,
    get_media_urls_for_refund_item,
    get_category_hierarchy,
)
from rest_framework.validators import UniqueTogetherValidator
from inventories.enums import ItemAssignmentStatus


class RefundItemInstanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = RefundItemInstance
        fields = "__all__"

    def validate(self, attrs):

        refund_amount = attrs.get("refund_amount", 0.0)
        original_amount = attrs.get("original_amount", 0.0)

        if refund_amount > original_amount:
            raise serializers.ValidationError(
                {"refund_amount": "Refund amount cannot exceed original amount."}
            )
        return attrs


class RefundItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = RefundItem
        fields = "__all__"

    def validate(self, attrs):
        refund_amount = attrs.get("refund_amount", 0.0)
        original_amount = attrs.get("original_amount", 0.0)

        if refund_amount > original_amount:
            raise serializers.ValidationError(
                {"refund_amount": "Refund amount cannot exceed original amount."}
            )
        return attrs


class RefundForProofSerializer(serializers.ModelSerializer):
    """
    Serializer for the Refund model.
    """

    service = SerializerMethodField()
    additional_hours = SerializerMethodField()
    additional_services = SerializerMethodField()
    inventories = SerializerMethodField()
    rejected_inventory_items = SerializerMethodField()

    class Meta:
        model = Refund
        fields = [
            "id",
            "job",
            "service",
            "additional_hours",
            "additional_services",
            "inventories",
            "rejected_inventory_items",
        ]

    def get_service(self, obj):
        service = obj.items.filter(type=RefundItemType.SERVICE.value).first()
        if not service:
            return {}

        media_qs = get_media_urls_for_refund_item(service)
        return {
            "id": service.id,
            "charge_id": service.charge_id,
            "original_amount": round(service.original_amount, 2),
            "refund_amount": round(service.refund_amount, 2),
            "media_urls": [media.oss_object_key for media in media_qs],
            "segregation_type_name": (
                service.job.segregation_type.name if obj.job.segregation_type else None
            ),
        }

    def get_additional_hours(self, obj):
        ah = obj.items.filter(type=RefundItemType.ADDITIONAL_HOURS.value).first()
        if not ah:
            return {}

        media_qs = get_media_urls_for_refund_item(ah)
        return {
            "id": ah.id,
            "job_adds_on_request": ah.job_adds_on_request_id,
            "hours": ah.job_adds_on_request.no_of_hours,
            "charge_id": ah.charge_id,
            "original_amount": round(ah.original_amount, 2),
            "refund_amount": round(ah.refund_amount, 2),
            "media_urls": [media.oss_object_key for media in media_qs],
        }

    def get_additional_services(self, obj):
        service = obj.items.filter(type=RefundItemType.ADDITIONAL_SERVICE.value).first()
        if not service:
            return {}

        media_qs = get_media_urls_for_refund_item(service)
        return {
            "id": service.id,
            "job_adds_on_request": service.job_adds_on_request_id,
            "category": (
                service.job_adds_on_request.segregation_type.category.parent_category.name
                if service.job_adds_on_request.segregation_type
                and service.job_adds_on_request.segregation_type.category
                and service.job_adds_on_request.segregation_type.category.parent_category
                else None
            ),
            "subcategory": (
                service.job_adds_on_request.segregation_type.category.name
                if service.job_adds_on_request.segregation_type
                and service.job_adds_on_request.segregation_type.category
                else None
            ),
            "segregation_type_name": (
                service.job_adds_on_request.segregation_type.name
                if service.job_adds_on_request.segregation_type
                else None
            ),
            "charge_id": service.charge_id,
            "original_amount": round(service.original_amount, 2),
            "refund_amount": round(service.refund_amount, 2),
            "media_urls": [media.oss_object_key for media in media_qs],
        }

    def get_inventories(self, obj):

        inventories_obj = obj.items.filter(
            type=RefundItemType.INVENTORY.value
        ).prefetch_related("instances")
        inventories = [
            i
            for i in inventories_obj
            if i.refund.reason == RefundReason.UNUSED_INVENTORY
        ]
        return [
            {
                "id": inv.id,
                "inventory_request": inv.inventory_request_id,
                "charge_id": inv.charge_id,
                "original_amount": round(inv.original_amount, 2),
                "refund_amount": round(inv.refund_amount, 2),
                "instances": [
                    {
                        "id": item.id,
                        "item_assignment": item.item_assignment.id,
                        "item_name": item.item_assignment.item_instance.batch.item.name,
                        "item_barcode": item.item_assignment.item_instance.batch.item.barcode,
                        "barcode": item.barcode,
                        "original_amount": item.original_amount,
                        "refund_amount": item.refund_amount,
                    }
                    for item in inv.instances.filter(
                        inventory_request_item__isnull=True
                    )
                ],
                "media_urls": [
                    media.oss_object_key
                    for media in get_media_urls_for_refund_item(inv)
                ],
            }
            for inv in inventories
        ]

    def get_rejected_inventory_items(self, obj):
        rejected_inventory_obj = obj.items.filter(type=RefundItemType.INVENTORY.value)
        rejected_inventory = [
            i
            for i in rejected_inventory_obj
            if i.refund.reason == RefundReason.REJECTED_INVENTORY_REQUEST
        ]
        data = [
            {
                "id": inv.id,
                "inventory_request": inv.inventory_request_id,
                "charge_id": inv.charge_id,
                "original_amount": round(inv.original_amount, 2),
                "refund_amount": round(inv.refund_amount, 2),
                "media_urls": [
                    media.oss_object_key
                    for media in get_media_urls_for_refund_item(inv)
                ],
                "instances": [
                    {
                        "id": item.id,
                        "item_name": item.inventory_request_item.item.name,
                        "item_barcode": item.inventory_request_item.item.barcode,
                        "quantity": item.quantity,
                        "original_amount": item.original_amount,
                        "refund_amount": item.refund_amount,
                    }
                    for item in inv.instances.filter(
                        inventory_request_item__isnull=False
                    )
                ],
            }
            for inv in rejected_inventory
        ]
        return data


class RefundSerializer(serializers.ModelSerializer):
    client_name = SerializerMethodField()
    service = SerializerMethodField()
    additional_hours = SerializerMethodField()
    additional_services = SerializerMethodField()
    processed_by = SerializerMethodField()
    refund_amount = SerializerMethodField()
    used_inventory_items = SerializerMethodField()
    unused_inventory_items = SerializerMethodField()
    rejected_inventory_items = SerializerMethodField()
    category = SerializerMethodField()
    subcategory = SerializerMethodField()
    job_category_type = SerializerMethodField()

    class Meta:
        model = Refund
        fields = [
            "id",
            "created_at",
            "updated_at",
            "reason",
            "type",
            "status",
            "description",
            "job",
            "category",
            "subcategory",
            "job_category_type",
            "client_name",
            "processed_by",
            "refund_amount",
            "service",
            "additional_hours",
            "additional_services",
            "used_inventory_items",
            "unused_inventory_items",
            "rejected_inventory_items",
        ]

    def save(self, **kwargs):
        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = Refund(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance

    def get_service(self, obj):
        service = obj.items.filter(type=RefundItemType.SERVICE.value).first()
        if not service:
            return {}

        media_qs = get_media_urls_for_refund_item(service)
        return {
            "id": service.id,
            "charge_id": service.charge_id,
            "original_amount": round(service.original_amount, 2),
            "refund_amount": round(service.refund_amount, 2),
            "media_urls": [media.oss_object_key for media in media_qs],
            "segregation_type_name": (
                service.job.segregation_type.name if obj.job.segregation_type else None
            ),
        }

    def get_additional_hours(self, obj):
        ah = obj.items.filter(type=RefundItemType.ADDITIONAL_HOURS.value).first()
        if not ah:
            return {}

        media_qs = get_media_urls_for_refund_item(ah)
        return {
            "id": ah.id,
            "job_adds_on_request": ah.job_adds_on_request_id,
            "hours": ah.job_adds_on_request.no_of_hours,
            "charge_id": ah.charge_id,
            "original_amount": round(ah.original_amount, 2),
            "refund_amount": round(ah.refund_amount, 2),
            "media_urls": [media.oss_object_key for media in media_qs],
        }

    def get_additional_services(self, obj):
        service = obj.items.filter(type=RefundItemType.ADDITIONAL_SERVICE.value).first()
        if not service:
            return {}

        media_qs = get_media_urls_for_refund_item(service)
        return {
            "id": service.id,
            "job_adds_on_request": service.job_adds_on_request_id,
            "category": (
                service.job_adds_on_request.segregation_type.category.parent_category.name
                if service.job_adds_on_request.segregation_type
                and service.job_adds_on_request.segregation_type.category
                and service.job_adds_on_request.segregation_type.category.parent_category
                else None
            ),
            "subcategory": (
                service.job_adds_on_request.segregation_type.category.name
                if service.job_adds_on_request.segregation_type
                and service.job_adds_on_request.segregation_type.category
                else None
            ),
            "segregation_type_name": (
                service.job_adds_on_request.segregation_type.name
                if service.job_adds_on_request.segregation_type
                else None
            ),
            "charge_id": service.charge_id,
            "original_amount": round(service.original_amount, 2),
            "refund_amount": round(service.refund_amount, 2),
            "media_urls": [media.oss_object_key for media in media_qs],
        }

    def get_client_name(self, obj):
        client = obj.job.client
        return f"{client.first_name} {client.last_name}" if client else "Unknown Client"

    def get_processed_by(self, obj):
        last_entry = obj.status_history.order_by("-created_at").first()
        if last_entry and last_entry.changed_by:
            user = last_entry.changed_by
            return f"{user.first_name} {user.last_name}"
        return None

    def get_refund_amount(self, obj):
        return get_refund_total_refund_amount(refund=obj)

    def get_used_inventory_items(self, obj):
        used_items = RefundItemInstance.objects.filter(
            refund_item__refund=obj,
            item_assignment__status=ItemAssignmentStatus.USED.value,
        )
        print(used_items.count())
        print(used_items)
        return [
            {
                "id": item.id,
                "item_assignment": item.item_assignment.id,
                "item_name": item.item_assignment.item_instance.batch.item.name,
                "item_barcode": item.item_assignment.item_instance.batch.item.barcode,
                "barcode": item.barcode,
                "charge_id": item.refund_item.charge_id,
                "inventory_request": item.refund_item.inventory_request_id,
                "original_amount": item.original_amount,
                "refund_amount": item.refund_amount,
            }
            for item in used_items
        ]

    def get_unused_inventory_items(self, obj):
        unused_items = RefundItemInstance.objects.filter(
            refund_item__refund=obj,
            item_assignment__status__in=[
                ItemAssignmentStatus.UNUSED.value,
                ItemAssignmentStatus.REQUESTED_RETURNED.value,
                ItemAssignmentStatus.RETURNED.value,
                ItemAssignmentStatus.LOST.value,
                ItemAssignmentStatus.DAMAGED.value,
            ],
        )
        print(unused_items.count())
        print(unused_items)
        return [
            {
                "id": item.id,
                "item_assignment": item.item_assignment.id,
                "item_name": item.item_assignment.item_instance.batch.item.name,
                "item_barcode": item.item_assignment.item_instance.batch.item.barcode,
                "barcode": item.barcode,
                "charge_id": item.refund_item.charge_id,
                "inventory_request": item.refund_item.inventory_request_id,
                "original_amount": item.original_amount,
                "refund_amount": item.refund_amount,
            }
            for item in unused_items
        ]

    def get_rejected_inventory_items(self, obj):
        rejected_items = (
            obj.items.all()
            .first()
            .instances.filter(inventory_request_item__isnull=False)
        )
        data = (
            [
                {
                    "id": item.inventory_request_item.item.id,
                    "item_name": item.inventory_request_item.item.name,
                    "item_barcode": item.inventory_request_item.item.barcode,
                    "charge_id": item.refund_item.charge_id,
                    "inventory_request": item.refund_item.inventory_request_id,
                    "original_amount": item.original_amount,
                    "refund_amount": item.refund_amount,
                    "quantity": item.quantity,
                }
                for item in rejected_items
            ]
            if rejected_items
            else []
        )

        print("🧾 Rejected Inventory Items:", data)
        return data

    def get_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj.job)
        return category_hierarchy[1] if category_hierarchy else None

    def get_subcategory(self, obj):
        category_hierarchy = get_category_hierarchy(obj.job)
        return category_hierarchy[0] if len(category_hierarchy) > 1 else None

    def get_job_category_type(self, obj):
        return obj.job.job_category_type if obj.job.job_category_type else None
