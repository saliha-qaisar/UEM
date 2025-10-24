from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers
from jobs.enums.adds_on_status import AddsOnStatus
from jobs.enums.adds_on_type import AddsOnType
from jobs.enums.invoice_type import InvoiceType
from jobs.enums.job_type import JobType
from jobs.serializers.media_serializer import MediaBasicSerializer, MediaSerializer

from users.serializers import (
    ClientSerializer,
    EmployeeBasicSerializer,
    EmployeeSerializer,
)
from jobs.models import Job, JobEmployee, Media
from rest_framework.serializers import ModelSerializer, SerializerMethodField
from jobs.utils.job_utility import get_category_hierarchy
from jobs.enums import MediaType
from users.serializers import ClientSerializer, EmployeeSerializer
from jobs.utils import get_job_total_refund_amount

from inventories.utils import get_inventory_price_against_a_job


class JobEmployeeSerializer(ModelSerializer):
    employee = EmployeeSerializer()
    proof_of_arrival = SerializerMethodField()

    class Meta:
        model = JobEmployee
        fields = [
            "employee",
            "count",
            "status",
            "cancellation_reason",
            "proof_of_arrival",
        ]

    def get_proof_of_arrival(self, obj):
        return MediaSerializer.get_media_by_category(obj, MediaType.DEFAULT.value)


class JobEmployeeBasicSerializer(ModelSerializer):
    category = SerializerMethodField()
    sub_category = SerializerMethodField()
    date = SerializerMethodField()
    start_time = SerializerMethodField()
    end_time = SerializerMethodField()
    price = SerializerMethodField()
    segregation_type_name = SerializerMethodField()
    latitude = SerializerMethodField()
    longitude = SerializerMethodField()
    address = SerializerMethodField()
    detailed_address = SerializerMethodField()

    class Meta:
        model = JobEmployee
        fields = [
            "job",
            "employee",
            "expiry_at",
            "category",
            "sub_category",
            "date",
            "start_time",
            "end_time",
            "segregation_type_name",
            "price",
            "latitude",
            "longitude",
            "detailed_address",
            "address",
            "status",
        ]

    def get_category(self, obj):
        if obj.job:
            category_hierarchy = get_category_hierarchy(obj.job)

            return category_hierarchy[1] if category_hierarchy else None
        else:
            return None

    def get_sub_category(self, obj):
        if obj.job:
            category_hierarchy = get_category_hierarchy(obj.job)
            return category_hierarchy[0] if len(category_hierarchy) > 1 else None
        else:
            return None

    def get_date(self, obj):
        if obj.job:
            return obj.job.booking.date if hasattr(obj.job, "booking") else None
        else:
            return None

    def get_start_time(self, obj):
        if obj.job:
            return obj.job.booking.start_time if hasattr(obj.job, "booking") else None
        else:
            return None

    def get_end_time(self, obj):
        if obj.job:
            return obj.job.booking.end_time if hasattr(obj.job, "booking") else None
        else:
            return None

    def get_segregation_type_name(self, obj):
        if obj.job:
            return obj.job.segregation_type.name if obj.job.segregation_type else None
        else:
            return None

    def get_price(self, obj):
        return obj.job.price if obj.job else None

    def get_latitude(self, obj):
        return obj.job.latitude if obj.job else None

    def get_longitude(self, obj):
        return obj.job.longitude if obj.job else None

    def get_detailed_address(self, obj):
        if obj.job:
            return obj.job.detailed_address if obj.job.detailed_address else None
        else:
            return None

    def get_address(self, obj):
        if obj.job:
            return obj.job.address if obj.job.address else None
        else:
            return None


class JobBasicSerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    inventory_prices = SerializerMethodField()
    category = SerializerMethodField()
    sub_category = SerializerMethodField()
    date = SerializerMethodField()
    start_time = SerializerMethodField()
    end_time = SerializerMethodField()
    client_feedback_media = SerializerMethodField()
    client_attachment_media = SerializerMethodField()
    worker_before_media = SerializerMethodField()
    worker_after_media = SerializerMethodField()
    estimated_complete_time = SerializerMethodField()
    invoice_id = SerializerMethodField()
    no_of_hours = SerializerMethodField()
    no_of_employees = SerializerMethodField()
    adds_on_hours = SerializerMethodField()
    adds_on_services = SerializerMethodField()
    adds_on_hours_request = SerializerMethodField()
    adds_on_services_request = SerializerMethodField()
    payment_url = SerializerMethodField()

    def get_date(self, obj):
        return obj.booking.date if hasattr(obj, "booking") else None

    def get_start_time(self, obj):
        return obj.booking.start_time if hasattr(obj, "booking") else None

    def get_end_time(self, obj):
        return obj.booking.end_time if hasattr(obj, "booking") else None

    def get_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)

        return category_hierarchy[1] if category_hierarchy else None

    def get_sub_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)
        return category_hierarchy[0] if len(category_hierarchy) > 1 else None

    def get_inventory_prices(self, obj):
        return get_inventory_price_against_a_job(obj)

    def get_client_feedback_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.CLIENT_FEEDBACK.value
        )

    def get_client_attachment_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.CLIENT_ATTACHMENT.value
        )  # update type as needed

    def get_worker_before_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.WORKER_BEFORE_JOB.value
        )

    def get_worker_after_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.WORKER_AFTER_JOB.value
        )

    def get_estimated_complete_time(self, obj):
        from jobs.utils.job_utility import get_job_hours

        if hasattr(obj, "booking"):
            return int(obj.booking.estimated_completed_hours)

        extra_hours = obj.additional_adds_on_hours or 0
        return int(get_job_hours(obj)) + extra_hours

    def get_invoice_id(self, obj):

        return (
            obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first().id
            if obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        )

    def get_payment_url(self, obj):
        return (
            obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value)
            .first()
            .payment_url
            if obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        )

    def get_no_of_employees(self, obj):
        from jobs.utils.job_utility import get_job_employees

        return int(get_job_employees(obj))

    def get_no_of_hours(self, obj):
        from jobs.utils.job_utility import get_job_hours

        return int(get_job_hours(obj))

    def get_adds_on_hours_request(self, obj):
        add_on_hour = obj.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value,
            status__in=[AddsOnStatus.PENDING_PAYMENT.value],
        ).first()
        if add_on_hour:
            invoice = add_on_hour.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()
            return {
                "hours": add_on_hour.no_of_hours if add_on_hour else 0,
                "invoice_id": invoice.id if invoice else None,
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_services_request(self, obj):
        add_on_service = obj.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value,
            status__in=[AddsOnStatus.PENDING_PAYMENT.value],
        ).first()
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeBasicSerializer,
        )

        if add_on_service:
            invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()
            return {
                "segregation_type": (
                    SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                    if add_on_service
                    else None
                ),
                "invoice_id": invoice.id if invoice else None,
                "no_of_hours": (
                    add_on_service.no_of_hours
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_hours
                ),
                "no_of_employees": (
                    add_on_service.no_of_employees
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_employees
                ),
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_hours(self, obj):
        add_on_hour = obj.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value, status__in=[AddsOnStatus.PAID.value]
        ).first()
        if add_on_hour:
            invoice = add_on_hour.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()
            return {
                "hours": add_on_hour.no_of_hours if add_on_hour else 0,
                "invoice_id": invoice.id if invoice else None,
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_services(self, obj):
        add_on_service = obj.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value, status__in=[AddsOnStatus.PAID.value]
        ).first()
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeBasicSerializer,
        )

        if add_on_service:
            invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()
            return {
                "segregation_type": (
                    SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                    if add_on_service
                    else None
                ),
                "invoice_id": invoice.id if invoice else None,
                "no_of_hours": (
                    add_on_service.no_of_hours
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_hours
                ),
                "no_of_employees": (
                    add_on_service.no_of_employees
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_employees
                ),
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    class Meta:
        model = Job
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        from jobs.serializers import (
            SegregationTypeBasicSerializer,
        )

        representation["segregation_type"] = SegregationTypeBasicSerializer(
            instance.segregation_type
        ).data

        return representation


class JobSerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    inventory_prices = SerializerMethodField()
    client_feedback_media = SerializerMethodField()
    client_attachment_media = SerializerMethodField()
    worker_before_media = SerializerMethodField()
    worker_after_media = SerializerMethodField()
    estimated_complete_time = SerializerMethodField()
    invoice_id = SerializerMethodField()
    adds_on_hours = SerializerMethodField()
    adds_on_services = SerializerMethodField()
    adds_on_hours_request = SerializerMethodField()
    adds_on_services_request = SerializerMethodField()
    payment_url = SerializerMethodField()
    refund_amount = SerializerMethodField()

    class Meta:
        model = Job
        fields = "__all__"

    def get_inventory_prices(self, obj):
        return get_inventory_price_against_a_job(obj)

    def get_payment_url(self, obj):
        return (
            obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value)
            .first()
            .payment_url
            if obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        )

    def get_client_feedback_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.CLIENT_FEEDBACK.value
        )

    def get_client_attachment_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.CLIENT_ATTACHMENT.value
        )  # update type as needed

    def get_worker_before_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.WORKER_BEFORE_JOB.value
        )

    def get_worker_after_media(self, obj):
        return MediaSerializer.get_media_by_category(
            obj, MediaType.WORKER_AFTER_JOB.value
        )

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        employees_data = JobEmployee.objects.filter(job=instance)
        representation["employees"] = JobEmployeeSerializer(
            employees_data, many=True
        ).data
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeSerializer,
        )

        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data

        return representation

    def get_invoice_id(self, obj):

        return (
            obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first().id
            if obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        )

    def get_estimated_complete_time(self, obj):
        from jobs.utils.job_utility import get_job_hours

        return (
            int(obj.booking.estimated_completed_hours)
            if hasattr(obj, "booking")
            else int(get_job_hours(obj))
        )

    def get_adds_on_hours_request(self, obj):
        add_on_hour = obj.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value,
            status__in=[AddsOnStatus.PENDING_PAYMENT.value],
        ).first()
        if add_on_hour:
            invoice = add_on_hour.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()
            return {
                "hours": add_on_hour.no_of_hours if add_on_hour else 0,
                "invoice_id": invoice.id if invoice else None,
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_services_request(self, obj):
        add_on_service = obj.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value,
            status__in=[AddsOnStatus.PENDING_PAYMENT.value],
        ).first()
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeBasicSerializer,
        )

        if add_on_service:
            invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()
            return {
                "segregation_type": (
                    SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                    if add_on_service
                    else None
                ),
                "invoice_id": invoice.id if invoice else None,
                "no_of_hours": (
                    add_on_service.no_of_hours
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_hours
                ),
                "no_of_employees": (
                    add_on_service.no_of_employees
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_employees
                ),
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_hours(self, obj):
        add_on_hour = obj.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value, status__in=[AddsOnStatus.PAID.value]
        ).first()
        if add_on_hour:
            invoice = add_on_hour.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()
            return {
                "hours": add_on_hour.no_of_hours if add_on_hour else 0,
                "invoice_id": invoice.id if invoice else None,
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_services(self, obj):
        add_on_service = obj.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value, status__in=[AddsOnStatus.PAID.value]
        ).first()
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeBasicSerializer,
        )

        if add_on_service:
            invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()
            return {
                "segregation_type": (
                    SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                    if add_on_service
                    else None
                ),
                "invoice_id": invoice.id if invoice else None,
                "no_of_hours": (
                    add_on_service.no_of_hours
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_hours
                ),
                "no_of_employees": (
                    add_on_service.no_of_employees
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_employees
                ),
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_refund_amount(self, obj):
        return get_job_total_refund_amount(obj)


class JobForInvoiceSerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    invoice_id = SerializerMethodField()
    category = SerializerMethodField()
    sub_category = SerializerMethodField()
    date = SerializerMethodField()
    start_time = SerializerMethodField()
    end_time = SerializerMethodField()
    estimated_complete_time = SerializerMethodField()
    no_of_employees = SerializerMethodField()
    refund_amount = SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            "id",
            "client",
            "category",
            "sub_category",
            "segregation_type",
            "date",
            "start_time",
            "end_time",
            "status",
            "estimated_complete_time",
            "invoice_id",
            "employees",
            "no_of_employees",
            "refund_amount",
        ]

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        employees_data = JobEmployee.objects.filter(job=instance)
        representation["employees"] = JobEmployeeSerializer(
            employees_data, many=True
        ).data
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeSerializer,
        )

        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data

        return representation

    def get_invoice_id(self, obj):

        return (
            obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first().id
            if obj.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        )

    def get_date(self, obj):
        return obj.booking.date if hasattr(obj, "booking") else None

    def get_start_time(self, obj):
        return obj.booking.start_time if hasattr(obj, "booking") else None

    def get_end_time(self, obj):
        return obj.booking.end_time if hasattr(obj, "booking") else None

    def get_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)

        return category_hierarchy[1] if category_hierarchy else None

    def get_sub_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)
        return category_hierarchy[0] if len(category_hierarchy) > 1 else None

    def get_estimated_complete_time(self, obj):

        from jobs.utils.job_utility import get_job_hours

        return (
            int(obj.booking.estimated_completed_hours)
            if hasattr(obj, "booking")
            else int(get_job_hours(obj))
        )

    def get_no_of_employees(self, obj):
        from jobs.utils.job_utility import get_job_employees

        return int(get_job_employees(obj))

    def get_refund_amount(self, obj):
        return get_job_total_refund_amount(obj)


class JobEmployeeForDisputeSerializer(ModelSerializer):
    employee = EmployeeBasicSerializer()
    proof_of_arrival = SerializerMethodField()

    class Meta:
        model = JobEmployee
        fields = [
            "employee",
            "count",
            "status",
            "cancellation_reason",
            "proof_of_arrival",
        ]

    def get_proof_of_arrival(self, obj):
        return MediaSerializer.get_media_by_category(obj, MediaType.DEFAULT.value)


class JobForDisputeSerializer(serializers.ModelSerializer):
    inventory_prices = SerializerMethodField()
    category = SerializerMethodField()
    sub_category = SerializerMethodField()
    date = SerializerMethodField()
    start_time = SerializerMethodField()
    end_time = SerializerMethodField()
    estimated_complete_time = SerializerMethodField()
    no_of_hours = SerializerMethodField()
    no_of_employees = SerializerMethodField()
    adds_on_hours = SerializerMethodField()
    adds_on_services = SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            "id",
            "client",
            "category",
            "sub_category",
            "segregation_type",
            "date",
            "start_time",
            "end_time",
            "status",
            "estimated_complete_time",
            "employees",
            "inventory_prices",
            "no_of_hours",
            "no_of_employees",
            "adds_on_hours",
            "adds_on_services",
            "price",
        ]

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["client"] = ClientSerializer(instance.client).data
        employees_data = JobEmployee.objects.filter(job=instance)
        representation["employees"] = JobEmployeeForDisputeSerializer(
            employees_data, many=True
        ).data
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeSerializer,
        )

        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data

        return representation

    def get_estimated_complete_time(self, obj):
        from jobs.utils.job_utility import get_job_hours

        return (
            int(obj.booking.estimated_completed_hours)
            if hasattr(obj, "booking")
            else int(get_job_hours(obj))
        )

    def get_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)

        return category_hierarchy[1] if category_hierarchy else None

    def get_sub_category(self, obj):
        category_hierarchy = get_category_hierarchy(obj)
        return category_hierarchy[0] if len(category_hierarchy) > 1 else None

    def get_date(self, obj):
        return obj.booking.date if hasattr(obj, "booking") else None

    def get_start_time(self, obj):
        return obj.booking.start_time if hasattr(obj, "booking") else None

    def get_end_time(self, obj):
        return obj.booking.end_time if hasattr(obj, "booking") else None

    def get_inventory_prices(self, obj):
        return get_inventory_price_against_a_job(obj)

    def get_no_of_employees(self, obj):
        from jobs.utils.job_utility import get_job_employees

        return int(get_job_employees(obj))

    def get_no_of_hours(self, obj):
        from jobs.utils.job_utility import get_job_hours

        return int(get_job_hours(obj))

    def get_adds_on_hours(self, obj):
        add_on_hour = obj.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value, status__in=[AddsOnStatus.PAID.value]
        ).first()
        if add_on_hour:
            invoice = add_on_hour.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()
            return {
                "id": add_on_hour.id,
                "created_at": add_on_hour.created_at,
                "hours": add_on_hour.no_of_hours if add_on_hour else 0,
                "invoice_id": invoice.id if invoice else None,
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}

    def get_adds_on_services(self, obj):
        add_on_service = obj.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value, status__in=[AddsOnStatus.PAID.value]
        ).first()
        from jobs.serializers.seggregationn_type_serializer import (
            SegregationTypeBasicSerializer,
        )

        if add_on_service:
            invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()
            return {
                "id": add_on_service.id,
                "created_at": add_on_service.created_at,
                "segregation_type": (
                    SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                    if add_on_service
                    else None
                ),
                "invoice_id": invoice.id if invoice else None,
                "no_of_hours": (
                    add_on_service.no_of_hours
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_hours
                ),
                "no_of_employees": (
                    add_on_service.no_of_employees
                    if add_on_service
                    and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                    else add_on_service.segregation_type.no_of_employees
                ),
                "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            }
        return {}
