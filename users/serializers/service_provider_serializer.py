import json
from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import serializers


from users.models import ServiceProvider
from users.utils import CommonUserFieldsMixin
from users.serializers import EmployeeSerializer, EmployeeRegistrationSerializer

load_dotenv(override=True)


class ServiceProviderSerializer(EmployeeSerializer):
    """
    Serializer for the Service Provider model.

    """

    workload_limit = serializers.IntegerField(required=True)
    company_name = serializers.CharField(max_length=255, required=True)
    vat_number = serializers.CharField(max_length=50, required=True)
    iban_number = serializers.CharField(max_length=50, required=True)
    company_registration_number = serializers.CharField(max_length=50, required=True)

    class Meta:
        model = ServiceProvider
        fields = (
            list(EmployeeSerializer().get_fields().keys())
            + ["current_effective_date", "previous_effective_date"]
            + [
                "workload_limit",
                "company_name",
                "vat_number",
                "iban_number",
                "company_registration_number",
            ]
        )


class ServiceProviderRegistrationSerializer(EmployeeRegistrationSerializer):

    class Meta:
        model = ServiceProvider
        fields = EmployeeRegistrationSerializer.Meta.fields + [
            "workload_limit",
            "company_name",
            "vat_number",
            "iban_number",
            "company_registration_number",
        ]

    def create(self, validated_data):
        """Override to create a ServiceProvider instead of an Employee."""
        validated_data["username"] = validated_data["phone_number"]
        skills = json.loads(validated_data.pop("skills", "[]"))

        service_provider = ServiceProvider.objects.create_service_provider(
            **validated_data
        )

        service_provider.skills.set(skills)
        return service_provider
