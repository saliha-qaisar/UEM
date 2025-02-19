import json
from dotenv import load_dotenv
from rest_framework import serializers


from jobs.models.attachment import Attachment
from jobs.serializers.attachment_serializer import AttachmentSerializer
from users.models import ServiceProvider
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
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = ServiceProvider
        fields = (
            list(EmployeeSerializer().get_fields().keys())
            + ["current_effective_date", "previous_effective_date", "attachments"]
            + [
                "workload_limit",
                "company_name",
                "vat_number",
                "iban_number",
                "company_registration_number",
            ]
        )

    def get_attachments(self, obj):
        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a service provider and append it to that service_provider in attachments field.
        attachments don't exist on Model Level.

        """
        attachments = Attachment.objects.filter(service_provider=obj)
        serializer = AttachmentSerializer(attachments, many=True)
        return serializer.data


class ServiceProviderRegistrationSerializer(EmployeeRegistrationSerializer):
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = ServiceProvider
        fields = EmployeeRegistrationSerializer.Meta.fields + [
            "workload_limit",
            "company_name",
            "vat_number",
            "iban_number",
            "company_registration_number",
            "attachments",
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

    def get_attachments(self, obj):
        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a category and append it to that category in segregation_types field.
        attachments don't exist on Model Level.

        """
        attachments = Attachment.objects.filter(service_provider=obj)
        serializer = AttachmentSerializer(attachments, many=True)
        return serializer.data
