from rest_framework import serializers
from rest_framework.serializers import SerializerMethodField
from jobs.models import Refund, RefundItem, RefundItemInstance
from jobs.enums import RefundItemType
from jobs.utils import get_refund_total_refund_amount, get_media_urls_for_refund_item
from rest_framework.validators import UniqueTogetherValidator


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
        # validators = [
        #     UniqueTogetherValidator(
        #         queryset=RefundItem.objects.all(),
        #         fields=["refund", "job"],
        #         message="This job is already linked to this refund."
        #     ),
        #     UniqueTogetherValidator(
        #         queryset=RefundItem.objects.all(),
        #         fields=["refund", "job_adds_on_request"],
        #         message="This add-on request is already linked to this refund."
        #     ),
        #     UniqueTogetherValidator(
        #         queryset=RefundItem.objects.all(),
        #         fields=["refund", "inventory_request"],
        #         message="This inventory request is already linked to this refund."
        #     ),
        # ]

    def validate(self, attrs):
        refund_amount = attrs.get("refund_amount", 0.0)
        original_amount = attrs.get("original_amount", 0.0)

        if refund_amount > original_amount:
            raise serializers.ValidationError(
                {"refund_amount": "Refund amount cannot exceed original amount."}
            )
        return attrs


class RefundSerializer(serializers.ModelSerializer):
    """
    Serializer for the Refund model.
    """

    services = SerializerMethodField()
    additional_hours = SerializerMethodField()
    additional_services = SerializerMethodField()
    inventories = SerializerMethodField()
    client_name = SerializerMethodField()
    refund_amount = SerializerMethodField()
    processed_by = SerializerMethodField()

    class Meta:
        model = Refund
        fields = [
            "id",
            "job",
            "client_name",
            "reason",
            "description",
            "type",
            "status",
            "refund_amount",
            "services",
            "additional_hours",
            "additional_services",
            "inventories",
            "processed_by",
            "created_at",
            "updated_at",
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

    def get_services(self, obj):
        services = obj.items.filter(type=RefundItemType.SERVICE.value)
        result = []

        for service in services:
            media_qs = get_media_urls_for_refund_item(service)
            result.append(
                {
                    "id": service.id,
                    "charge_id": service.charge_id,
                    "original_amount": round(service.original_amount, 2),
                    "refund_amount": round(service.refund_amount, 2),
                    "media_urls": [media.oss_object_key for media in media_qs],
                }
            )

        return result

    def get_additional_hours(self, obj):
        additional_hours_items = obj.items.filter(
            type=RefundItemType.ADDITIONAL_HOURS.value
        )
        result = []

        for ah in additional_hours_items:
            media_qs = get_media_urls_for_refund_item(ah)
            result.append(
                {
                    "id": ah.id,
                    "job_adds_on_request": ah.job_adds_on_request_id,
                    "charge_id": ah.charge_id,
                    "original_amount": round(ah.original_amount, 2),
                    "refund_amount": round(ah.refund_amount, 2),
                    "media_urls": [media.oss_object_key for media in media_qs],
                }
            )

        return result

    def get_additional_services(self, obj):
        additional_services_items = obj.items.filter(
            type=RefundItemType.ADDITIONAL_SERVICE.value
        )
        result = []

        for service in additional_services_items:
            media_qs = get_media_urls_for_refund_item(service)
            result.append(
                {
                    "id": service.id,
                    "job_adds_on_request": service.job_adds_on_request_id,
                    "charge_id": service.charge_id,
                    "original_amount": round(service.original_amount, 2),
                    "refund_amount": round(service.refund_amount, 2),
                    "media_urls": [media.oss_object_key for media in media_qs],
                }
            )

        return result

    def get_inventories(self, obj):
        inventories = obj.items.filter(
            type=RefundItemType.INVENTORY.value
        ).prefetch_related("instances")
        return [
            {
                "id": inv.id,
                "inventory_request": inv.inventory_request_id,
                "charge_id": inv.charge_id,
                "original_amount": round(
                    sum(inst.original_amount for inst in inv.instances.all()), 2
                ),
                "refund_amount": round(
                    sum(inst.refund_amount for inst in inv.instances.all()), 2
                ),
                "instances": list(
                    inv.instances.all().values(
                        "id",
                        "item_assignment_id",
                        "barcode",
                        "original_amount",
                        "refund_amount",
                    )
                ),
                "media_urls": [
                    media.oss_object_key
                    for media in get_media_urls_for_refund_item(inv)
                ],
            }
            for inv in inventories
        ]

    def get_client_name(self, obj):
        client = obj.job.client
        return f"{client.first_name} {client.last_name}" if client else "Unknown Client"

    def get_refund_amount(self, obj):
        return get_refund_total_refund_amount(refund=obj)

    def get_processed_by(self, obj):
        last_entry = obj.status_history.order_by("-created_at").first()
        if last_entry and last_entry.changed_by:
            user = last_entry.changed_by
            return f"{user.first_name} {user.last_name}"
        return None
