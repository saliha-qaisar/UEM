from rest_framework.serializers import SerializerMethodField, ModelSerializer

from jobs.models import Invoice
from jobs.serializers import JobBasicSerializer


class InvoiceSerializer(ModelSerializer):
    inventory_request = SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "job",
            "total_amount",
            "invoice_date",
            "invoice_type",
            "status",
            "expiry_at",
            "service_price",
            "tax_percentage",
            "inventory_request",
            "payment_url",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["job"] = JobBasicSerializer(instance.job).data
        return representation

    def get_inventory_request(self, obj):
        inventory_requests = obj.job.inventory_requests.exclude(
            status__in=["PENDING_PAYMENT", "REJECTED"]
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
