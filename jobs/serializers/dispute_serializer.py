from rest_framework import serializers
from jobs.models import Dispute
from jobs.serializers import (
    JobForInvoiceSerializer,
    JobAddsOnForDisputeSerializer,
)

from inventories.serializers import InventoryRequestForDisputeSerializer


class DisputeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dispute
        fields = '__all__'
        read_only_fields = ['resolved_at', 'created_at', 'updated_at']

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['job'] = JobForInvoiceSerializer(instance.job).data
        representation['job_adds_on_request'] = (
            JobAddsOnForDisputeSerializer(instance.job_adds_on_request).data
            if instance.job_adds_on_request
            else None
        )
        representation['inventory_request'] = (
            InventoryRequestForDisputeSerializer(instance.inventory_request).data
            if instance.inventory_request
            else None
        )

        return representation
