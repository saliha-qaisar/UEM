import json
from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import serializers


from users.models import ServiceProvider
from users.utils import CommonUserFieldsMixin


load_dotenv(override=True)


class ServiceProviderSerializer(serializers.Serializer):
    """
    Serializer for the Service Provider model.

    """

    id = serializers.IntegerField(read_only=True)
    company_name = serializers.CharField(required=True)
    company_registration_number = serializers.CharField(required=True)
    vat_number = serializers.CharField(required=True)
    iban_number = serializers.CharField(required=True)
    workload_limit = serializers.IntegerField(required=True)


class ServiceProviderRegistrationSerializer(serializers.ModelSerializer):

    class Meta:
        model = ServiceProvider
        fields = [
            "id",
            "company_name",
            "company_registration_number",
            "payment_type_additional_pay",
            "vat_number",
            "iban_number",
            "workload_limit",
        ] + CommonUserFieldsMixin.common_fields
