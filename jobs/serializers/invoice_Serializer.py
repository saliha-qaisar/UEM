from rest_framework.serializers import ModelSerializer

from jobs.models import Invoice
from jobs.serializers import JobSerializer


class InvoiceSerializer(ModelSerializer):
    class Meta:
        model = Invoice
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["job"] = JobSerializer(instance.job).data
        return representation
