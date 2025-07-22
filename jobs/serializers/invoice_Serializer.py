from rest_framework.serializers import SerializerMethodField, ModelSerializer

from inventories.serializers.inventory_request_serializer import (
    InventoryRequestSerializer,
)
from jobs.models import Invoice
from jobs.serializers import JobBasicSerializer
from inventories.enums import InventoryRequestStatus


class BaseInvoiceSerializer(ModelSerializer):
    class Meta:
        model = Invoice
        fields = [
            "id",
            "total_amount",
            "invoice_date",
            "invoice_type",
            "status",
            "expiry_at",
            "service_price",
            "tax_percentage",
            "payment_url",
        ]


class JobInvoiceSerializer(BaseInvoiceSerializer):
    inventory_request = SerializerMethodField()

    class Meta(BaseInvoiceSerializer.Meta):
        fields = BaseInvoiceSerializer.Meta.fields + ["job", "inventory_request"]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["job"] = JobBasicSerializer(instance.job).data
        return representation

    def get_inventory_request(self, obj):
        inventory_requests = obj.job.inventory_requests.exclude(
            status__in=[
                InventoryRequestStatus.PENDING_PAYMENT.value,
                InventoryRequestStatus.REJECTED.value,
            ]
        )

        result = []

        for inventory_request in inventory_requests:
            items = inventory_request.inventory_request_items.all()

            for iri in items:
                item = iri.item
                quantity = iri.quantity
                price = iri.sale_price

                result.append(
                    {
                        "item_id": item.id,
                        "item_name": item.name,
                        "quantity": quantity,
                        "price": price,
                        "total_amount": round(price * quantity, 2),
                        "inventory_request_id": inventory_request.id,
                    }
                )

        return result


class InventoryRequestInvoiceSerializer(BaseInvoiceSerializer):
    class Meta(BaseInvoiceSerializer.Meta):

        fields = BaseInvoiceSerializer.Meta.fields + ["inventory_request", "job"]
        extra_kwargs = {
            "job": {"write_only": True},  # 👈 This hides it from response
        }

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["inventory_request"] = InventoryRequestSerializer(
            instance.inventory_request
        ).data
        return representation
