import json

from django.contrib.contenttypes.models import ContentType
from django.forms import ValidationError
from dotenv import load_dotenv
from rest_framework import serializers

from jobs.models import Media
from jobs.serializers import MediaBasicSerializer
from users.models import ServiceProvider
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer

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
    media = serializers.SerializerMethodField()
    nationality = serializers.SerializerMethodField()

    class Meta:
        model = ServiceProvider
        fields = (
            list(EmployeeSerializer().get_fields().keys())
            + ["current_effective_date", "previous_effective_date", "media"]
            + [
                "workload_limit",
                "company_name",
                "vat_number",
                "iban_number",
                "company_registration_number",
            ]
        )

    def get_nationality(self, obj):
        return None

    def get_media(self, obj):
        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a service provider and append it to that service_provider in attachments field.
        attachments don't exist on Model Level.

        """
        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj), object_id=obj.id
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data

    def update(self, instance, validated_data, partial=False):
        skills = []
        if validated_data.get("skills", None) is not None:
            skills_data = validated_data.pop("skills", None)
            if isinstance(skills_data, list) and len(skills_data) == 1:
                skills_data = skills_data[0]

            if skills_data in (None, "", "[]"):
                skills = []
            else:
                try:
                    skills = json.loads(skills_data)  #
                except json.JSONDecodeError:
                    skills = []
            if skills == []:
                raise ValidationError(
                    "Skills can not be empty.At least One skill is required"
                )

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        if skills != []:
            instance.skills.set(skills)
        return instance


class ServiceProviderRegistrationSerializer(EmployeeRegistrationSerializer):
    media = serializers.SerializerMethodField()
    nationality = serializers.SerializerMethodField()

    class Meta:
        model = ServiceProvider
        fields = EmployeeRegistrationSerializer.Meta.fields + [
            "workload_limit",
            "company_name",
            "vat_number",
            "iban_number",
            "company_registration_number",
            "media",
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

    def get_nationality(self, obj):
        return None

    def get_media(self, obj):
        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a category and append it to that category in segregation_types field.
        attachments don't exist on Model Level.

        """
        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj), object_id=obj.id
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data
