from rest_framework import serializers
from jobs.models import Refund
from inventories.models.item_assignment import ItemAssignment
from jobs.models import JobAddsOnRequest
from jobs.enums import AddsOnType

from rest_framework import serializers
from inventories.models.item_assignment import ItemAssignment
from inventories.models.inventory_invoice import InventoryInvoice
from inventories.models.inventory_payment import InventoryPayment


class RefundableItemSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    charge_id = serializers.SerializerMethodField()
    per_unit_price = serializers.SerializerMethodField()
    barcode = serializers.SerializerMethodField()
    refundable_amount = serializers.SerializerMethodField()

    class Meta:
        model = ItemAssignment
        fields = [
            "id",
            "name",
            "barcode",
            "charge_id",
            "per_unit_price",
            "refundable_amount",
            "status",
        ]

    def get_name(self, obj):
        return f"{obj.item_instance.batch.item.name}"

    def get_barcode(self, obj):
        return f"{obj.item_instance.batch.item.barcode}"

    def get_charge_id(self, obj):
        print(obj)
        invoice = getattr(obj.item_instance.batch, "inventory_invoice", None)
        if invoice:
            payment = InventoryPayment.objects.filter(inventory_invoice=invoice).first()
            if payment:
                return payment.id
        return None

    def get_per_unit_price(self, obj):

        invoice = getattr(obj.item_instance.batch, "inventory_invoice", None)
        batch = obj.item_instance.batch

        if invoice and getattr(batch, "quantity", None):
            return round(invoice.amount_due / batch.quantity, 2)

        return batch.item.get_price()

    def get_refundable_amount(self, obj):

        unused_qty = getattr(
            obj, "unused_quantity", 1
        )  # adjust if unused_quantity is tracked
        per_unit = self.get_per_unit_price(obj)
        return round(unused_qty * per_unit, 2)


class RefundableAddonHoursSerializer(serializers.ModelSerializer):
    service_name = serializers.SerializerMethodField()
    service_price = serializers.SerializerMethodField()
    refundable_amount = serializers.SerializerMethodField()

    class Meta:
        model = JobAddsOnRequest
        fields = [
            "id",
            "service_name",
            "service_price",
            "refundable_amount",
        ]

    def get_service_name(self, obj):
        return f"Additional Hours ({obj.no_of_hours} hrs @ ${obj.rate_per_hour}/hr)"

    def get_service_price(self, obj):
        return obj.total_price

    def get_refundable_amount(self, obj):
        return obj.total_price


class RefundableAddonServicesSerializer(serializers.ModelSerializer):
    segregation_type = serializers.SerializerMethodField()
    service_price = serializers.SerializerMethodField()
    refundable_amount = serializers.SerializerMethodField()

    class Meta:
        model = JobAddsOnRequest
        fields = [
            "id",
            "segregation_type",
            "service_price",
            "refundable_amount",
        ]

    def get_segregation_type(self, obj):
        return obj.segregation_type.category.name if obj.segregation_type else "N/A"

    def get_service_price(self, obj):
        return obj.total_price

    def get_refundable_amount(self, obj):
        return obj.total_price


class RefundListSerializer(serializers.ModelSerializer):
    job_id = serializers.CharField(source='job.id', read_only=True)
    client_name = serializers.SerializerMethodField()
    refund_reason_display = serializers.CharField(
        source='get_refund_reason_display', read_only=True
    )
    refund_type_display = serializers.CharField(
        source='get_refund_type_display', read_only=True
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    processed_by_name = serializers.SerializerMethodField()
    date_time = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = Refund
        fields = [
            'id',  # Refund ID
            'job_id',  # Job ID
            'client_name',  # Client Name
            'refund_reason',  # Refund Reason (code)
            'refund_reason_display',  # Refund Reason (display)
            'refund_type',  # Refund Type (code)
            'refund_type_display',  # Refund Type (display)
            'amount',  # Amount
            'date_time',  # Date & Time
            'processed_by_name',  # Process by
            'status',  # Status (code)
            'status_display',  # Status (display)
        ]

    def get_client_name(self, obj):
        """Get client name from job relationship"""
        if obj.job and obj.job.client:
            client = obj.job.client
            last_name = client.last_name or ""
            return f"{client.first_name} {last_name}".strip()
        return "N/A"

    def get_processed_by_name(self, obj):
        """Get coordinator name who processed the refund"""
        if obj.processed_by_coordinator:
            coordinator = obj.processed_by_coordinator
            if hasattr(coordinator, 'get_full_name'):
                return coordinator.get_full_name()
            elif hasattr(coordinator, 'full_name'):
                return coordinator.full_name
            elif hasattr(coordinator, 'name'):
                return coordinator.name
            elif hasattr(coordinator, 'first_name') and hasattr(
                coordinator, 'last_name'
            ):
                return f"{coordinator.first_name} {coordinator.last_name}".strip()
            else:
                return str(coordinator)
        return "N/A"


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at')
