import json

from django.forms import Media, ValidationError
from dotenv import load_dotenv
from rest_framework import serializers

from users.models import ServiceProvider
from jobs.enums.media_type import MediaType
from jobs.models import Media
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer
from django.contrib.contenttypes.models import ContentType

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
    nationality = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()
    address = serializers.CharField(max_length=250, required=True)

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
                "address",
            ]
        )

    def get_nationality(self, obj):
        return None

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

    def get_media(self, obj):
        from jobs.serializers import MediaBasicSerializer

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj), object_id=obj.id
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data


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
            "address",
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
        from jobs.serializers import MediaBasicSerializer

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj), object_id=obj.id
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data
