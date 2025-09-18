from rest_framework import serializers
from inventories.models import ItemDamageReport
from users.serializers import CoordinatorBasicSerializer


class ItemDamageReportSerializer(serializers.ModelSerializer):
    """
    Serializer for ItemDamageReport model.
    """
    
    reported_by_details = CoordinatorBasicSerializer(source="reported_by", read_only=True)
    media_urls = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ItemDamageReport
        fields = "__all__"
        read_only_fields = ["batch_number", "reported_by", "item_instance", "batch"]

    def get_media_urls(self, obj):
        """
        Returns list of media URLs.
        """
        return obj.get_media_urls()

    def to_representation(self, instance):
        """
        Customize the representation to include additional context.
        """
        representation = super().to_representation(instance)
        
        if instance.batch:
            representation["batch_info"] = {
                "id": instance.batch.id,
                "batch_number": instance.batch.batch_number,
                "total_quantity": instance.batch.quantity,
                "available_quantity": instance.batch.get_available_quantity(),
            }
        
        if instance.item_instance:
            representation["item_instance_info"] = {
                "id": instance.item_instance.id,
                "serial_number": str(instance.item_instance.serial_number),
                "status": instance.item_instance.status,
            }
        
        return representation
