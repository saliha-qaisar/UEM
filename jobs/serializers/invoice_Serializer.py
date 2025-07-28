from rest_framework.serializers import SerializerMethodField, ModelSerializer

from inventories.serializers.inventory_request_serializer import (
    InventoryRequestSerializer,
)
from jobs.enums.adds_on_type import AddsOnType
from jobs.enums.invoice_type import InvoiceType
from jobs.enums.invoices_status import InvoiceStatus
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
            "created_at",
        ]


class JobsAddsOnInvoiceSerializer(BaseInvoiceSerializer):
    class Meta(BaseInvoiceSerializer.Meta):
        fields = BaseInvoiceSerializer.Meta.fields + ["add_on_request", "job"]
        extra_kwargs = {
            "job": {"write_only": True},
        }

    def to_representation(self, instance):
        from jobs.serializers.job_adds_on_serializer import JobAddsOnSerializer

        representation = super().to_representation(instance)
        representation["add_on_request"] = JobAddsOnSerializer(
            instance.add_on_request
        ).data
        return representation


class JobInvoiceSerializer(BaseInvoiceSerializer):
    inventory_request = SerializerMethodField()
    adds_on_hours_request = SerializerMethodField()
    adds_on_services_request = SerializerMethodField()

    class Meta(BaseInvoiceSerializer.Meta):
        fields = BaseInvoiceSerializer.Meta.fields + [
            "job",
            "inventory_request",
            "adds_on_hours_request",
            "adds_on_services_request",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["job"] = JobBasicSerializer(instance.job).data
        return representation

    def get_inventory_request(self, obj):
        invoices = Invoice.objects.filter(
            job=obj.job,
            invoice_type=InvoiceType.INVENTORY.value,
            status__in=(
                [InvoiceStatus.PAID.value]
                if self.context.get("status", None) is None
                else [self.context.get("status", None)]
            ),
        )
        results = []

        for invoice in invoices:
            inventory_request = invoice.inventory_request
            items = inventory_request.inventory_request_items.all()
            for iri in items:
                item = iri.item
                quantity = iri.quantity
                price = iri.sale_price

                results.append(
                    {
                        "item_id": item.id,
                        "item_name": item.name,
                        "quantity": quantity,
                        "price": price,
                        "total_amount": round(price * quantity, 2),
                        "inventory_request_id": inventory_request.id,
                    }
                )

        return results

    def get_adds_on_hours_request(self, obj):
        invoices = Invoice.objects.filter(
            job=obj.job,
            invoice_type=InvoiceType.ADDITIONAL_HOURS.value,
            status__in=(
                [InvoiceStatus.PAID.value]
                if self.context.get("status", None) is None
                else [self.context.get("status", None)]
            ),
        )
        results = []
        for invoice in invoices:
            add_on = invoice.add_on_request
            results.append(
                {
                    "hours": add_on.no_of_hours,
                    "invoice_id": invoice.id,
                    "service_price": round(invoice.service_price, 2),
                    "created_at": invoice.created_at,
                }
            )
        return results

    def get_adds_on_services_request(self, obj):
        invoices = Invoice.objects.filter(
            job=obj.job,
            invoice_type=InvoiceType.ADDITIONAL_SERVICE.value,
            status__in=(
                [InvoiceStatus.PAID.value]
                if self.context.get("status", None) is None
                else [self.context.get("status", None)]
            ),
        )
        results = []
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeBasicSerializer,
        )

        for invoice in invoices:
            add_on = invoice.add_on_request
            results.append(
                {
                    "segregation_type": (
                        SegregationTypeBasicSerializer(add_on.segregation_type).data
                        if add_on
                        else None
                    ),
                    "invoice_id": invoice.id,
                    "no_of_hours": add_on.no_of_hours if add_on else None,
                    "no_of_employees": add_on.no_of_employees if add_on else None,
                    "service_price": round(invoice.service_price, 2),
                    "created_at": invoice.created_at,
                }
            )
        return results


class InventoryRequestInvoiceSerializer(BaseInvoiceSerializer):
    class Meta(BaseInvoiceSerializer.Meta):

        fields = BaseInvoiceSerializer.Meta.fields + ["inventory_request", "job"]
        extra_kwargs = {
            "job": {"write_only": True},
        }

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["inventory_request"] = InventoryRequestSerializer(
            instance.inventory_request
        ).data
        return representation


class InventoryRequestInvoiceSerializer(BaseInvoiceSerializer):
    class Meta(BaseInvoiceSerializer.Meta):

        fields = BaseInvoiceSerializer.Meta.fields + ["inventory_request", "job"]
        extra_kwargs = {
            "job": {"write_only": True},
        }

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["inventory_request"] = InventoryRequestSerializer(
            instance.inventory_request
        ).data
        return representation
