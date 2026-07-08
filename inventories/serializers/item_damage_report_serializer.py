from rest_framework import serializers
from inventories.models import ItemDamageReport
from users.serializers import CoordinatorBasicSerializer
from inventories.enums import DamageStatus


class ItemDamageReportSerializer(serializers.ModelSerializer):

    id = serializers.IntegerField(read_only=True)
    item_name = serializers.SerializerMethodField(read_only=True)
    batch_barcode = serializers.SerializerMethodField(read_only=True)
    damage_source = serializers.CharField(required=False)  # Made writable
    date_time = serializers.SerializerMethodField(read_only=True)
    media_urls = serializers.SerializerMethodField(read_only=True)

    # Write-only fields (saved but not returned in response)
    item_instance = serializers.IntegerField(
        write_only=True, required=False
    )  # Added for creation - using IntegerField for simplicity
    reported_by = serializers.HiddenField(default=serializers.CurrentUserDefault())
    status = serializers.CharField(required=False)  # Made writable for updates
    notes = serializers.CharField(
        required=False, allow_blank=True
    )  # Made readable and writable

    class Meta:
        model = ItemDamageReport
        fields = [
            "id",
            "item_name",
            "batch_barcode",
            "damage_source",
            "date_time",
            "media_urls",
            "item_instance",
            "reported_by",
            "status",
            "notes",
        ]

    def get_item_name(self, obj):
        """Get item name from batch."""
        if (
            obj.item_instance
            and obj.item_instance.batch
            and obj.item_instance.batch.item
        ):
            return obj.item_instance.batch.item.name
        return None

    def get_batch_barcode(self, obj):
        """Get batch barcode/number."""
        if obj.item_instance and obj.item_instance.batch:
            return obj.item_instance.batch.batch_number
        return None

    def get_date_time(self, obj):
        """Get creation date and time."""
        return obj.created_at

    def get_media_urls(self, obj):
        """Get URLs of media attachments."""
        media_attachments = obj.get_media_attachments()
        urls = []
        for media in media_attachments:
            if media.oss_object_key and media.oss_object_key != "Null":
                # For external URLs stored in oss_object_key
                urls.append(media.oss_object_key)
            elif media.media:
                # For uploaded files
                urls.append(media.media.url)
        return urls

    def to_representation(self, instance):
        """
        Customize the representation for consistent format.
        """
        representation = super().to_representation(instance)

        ordered_representation = {
            "id": representation.get("id"),
            "item_name": representation.get("item_name"),
            "batch_barcode": representation.get("batch_barcode"),
            "damage_source": representation.get("damage_source"),
            "date_time": representation.get("date_time"),
            "media_urls": representation.get("media_urls"),
            "notes": representation.get("notes"),
            "status": representation.get("status"),
        }

        return ordered_representation

    def create(self, validated_data):
        """Custom create method to handle item_instance field."""
        item_instance_id = validated_data.pop("item_instance", None)
        if item_instance_id:
            from inventories.models import ItemInstance

            try:
                item_instance = ItemInstance.objects.get(id=item_instance_id)
                validated_data["item_instance"] = item_instance
            except ItemInstance.DoesNotExist:
                raise serializers.ValidationError(
                    {"item_instance": "Invalid item instance ID"}
                )

        return super().create(validated_data)

    def update(self, instance, validated_data):
        """Custom update method to handle item_instance field."""
        item_instance_id = validated_data.pop("item_instance", None)
        if item_instance_id:
            from inventories.models import ItemInstance

            try:
                item_instance = ItemInstance.objects.get(id=item_instance_id)
                validated_data["item_instance"] = item_instance
            except ItemInstance.DoesNotExist:
                raise serializers.ValidationError(
                    {"item_instance": "Invalid item instance ID"}
                )

        return super().update(instance, validated_data)
