from django.forms import ValidationError
from rest_framework.serializers import SerializerMethodField, ModelSerializer
from jobs.enums.adds_on_status import AddsOnStatus
from jobs.enums.adds_on_type import AddsOnType
from jobs.enums import JobType, JobStatus
from jobs.models import JobAddsOnRequest
from jobs.models.job import Job
from jobs.serializers import JobBasicSerializer, SegregationTypeBasicSerializer
from users.utils.serializers_utility import format_validation_errors


class JobAddsOnSerializer(ModelSerializer):
    invoice_id = SerializerMethodField()

    class Meta:
        model = JobAddsOnRequest
        fields = [
            "id",
            "job",
            "adds_on_type",
            "no_of_hours",
            "rate_per_hour",
            "total_price",
            "segregation_type",
            "created_at",
            "invoice_id",
            "status",
            "requested_by",
            "no_of_employees",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["job"] = JobBasicSerializer(instance.job).data
        representation["segregation_type"] = SegregationTypeBasicSerializer(
            instance.segregation_type
        ).data
        return representation

    def get_invoice_id(self, obj):
        return (
            obj.add_on_invoice.all().first().id
            if obj.add_on_invoice.all().first()
            else None
        )


class JobAddsOnForDisputeSerializer(ModelSerializer):
    invoice_id = SerializerMethodField()

    class Meta:
        model = JobAddsOnRequest
        fields = [
            "id",
            "job",
            "adds_on_type",
            "no_of_hours",
            "rate_per_hour",
            "total_price",
            "segregation_type",
            "created_at",
            "invoice_id",
            "status",
            "requested_by",
            "no_of_employees",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["segregation_type"] = SegregationTypeBasicSerializer(
            instance.segregation_type
        ).data
        return representation

    def get_invoice_id(self, obj):
        return (
            obj.add_on_invoice.all().first().id
            if obj.add_on_invoice.all().first()
            else None
        )
