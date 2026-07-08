import json
from datetime import date

from django.contrib.contenttypes.models import ContentType
from django.forms import ValidationError
from dotenv import load_dotenv
from rest_framework import serializers

from jobs.enums.media_type import MediaType
from jobs.models import Media
from users.enums import HistoryType
from users.models import Employee
from users.serializers.address_serializer import AddressSerializer
from users.serializers.history_serializer import HistorySerializer
from users.serializers.skill_serializer import SkillSerializer
from users.utils import CommonUserFieldsMixin, History

load_dotenv(override=True)


class EmployeeSerializer(serializers.Serializer):
    """
    Serializer for the employee model.

    """

    id = serializers.IntegerField(read_only=True)
    base_salary = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    payment_type = serializers.CharField(max_length=30, required=False)
    payment_type_additional_pay = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    email = serializers.EmailField(required=False)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    phone_number = serializers.CharField(required=True)
    employee_code = serializers.CharField(required=True)
    profile_picture = serializers.CharField(required=False, allow_null=True)
    date_of_birth = serializers.DateField(required=False)
    gender = serializers.CharField(required=False)
    status = serializers.CharField(required=False)
    addresses = serializers.SerializerMethodField()
    reporting_to = serializers.IntegerField(required=False)

    iqama_number = serializers.CharField(required=False)
    iqama_issue_date = serializers.DateField(required=False)
    iqama_expiry_date = serializers.DateField(required=False)
    nationality = serializers.CharField(required=False)
    joining_date = serializers.DateField(required=False)
    emergency_phone_number = serializers.CharField(required=False)
    passport_number = serializers.CharField(required=False)
    passport_issue_date = serializers.DateField(required=False)
    passport_expiry_date = serializers.DateField(required=False)

    current_designation = serializers.SerializerMethodField()
    designation = serializers.CharField(max_length=255, required=False)
    effective_date = serializers.DateField(required=False)
    previous_designations = serializers.SerializerMethodField()
    current_reporting_to = serializers.SerializerMethodField()
    previous_reporting_to = serializers.SerializerMethodField()
    current_effective_date = serializers.SerializerMethodField(allow_null=True)
    previous_effective_date = serializers.SerializerMethodField(allow_null=True)

    skills = serializers.CharField(required=False)
    shifts = serializers.JSONField(required=False)
    iqama_documents = serializers.SerializerMethodField()
    passport_documents = serializers.SerializerMethodField()

    def validate(self, attrs):
        iqama_expiry_date = attrs.get("iqama_expiry_date")
        if iqama_expiry_date and iqama_expiry_date < date.today():
            raise serializers.ValidationError(
                {"iqama_expiry_date": "Iqama expiry date cannot be in the past."}
            )

        passport_expiry_date = attrs.get("passport_expiry_date")
        if passport_expiry_date and passport_expiry_date < date.today():
            raise serializers.ValidationError(
                {"passport_expiry_date": "Passport expiry date cannot be in the past."}
            )
        return attrs

    def get_current_designation(self, obj):
        """Returns the current designation history as a nested serialized field."""
        current_designation = obj.designation_history.get("current")
        if current_designation:
            return HistorySerializer(
                History.get_object_from_dict(current_designation),
                context={"data_type": HistoryType.DESIGNATION},
            ).data
        return None

    def get_previous_designations(self, obj):
        """Returns the previous designations as a nested serialized field."""
        previous_designation = obj.designation_history.get("previous", [])
        return HistorySerializer(
            [History.get_object_from_dict(item) for item in previous_designation],
            context={"data_type": HistoryType.DESIGNATION},
            many=True,
        ).data

    def get_current_effective_date(self, obj):
        """Returns the current effective date history as a nested serialized field."""
        current_effective_date = obj.effective_date_history.get("current")
        if current_effective_date:
            return HistorySerializer(
                History.get_object_from_dict(current_effective_date),
                context={"data_type": HistoryType.EFFECTIVE_DATE},
            ).data
        return None

    def get_previous_effective_date(self, obj):
        """Returns the previous EFFECTIVE_DATE as a nested serialized field."""
        previous_effective_date = obj.effective_date_history.get("previous", [])
        return HistorySerializer(
            [History.get_object_from_dict(item) for item in previous_effective_date],
            context={"data_type": HistoryType.EFFECTIVE_DATE},
            many=True,
        ).data

    def get_current_reporting_to(self, obj):
        """Returns the current reporting manager history as a nested serialized field."""
        current_reporting_to = obj.reporting_history.get("current")
        if current_reporting_to:
            employee_id = current_reporting_to.get("id", None)
            if employee_id:
                employee = Employee.objects.get_employee_by_id(employee_id)
                return HistorySerializer(
                    History.get_object_from_dict(current_reporting_to),
                    context={
                        "data_type": HistoryType.REPORTING_TO,
                        "employee_data": EmployeeSerializer(employee).data,
                    },
                ).data
        return None

    def get_previous_reporting_to(self, obj):
        """Returns the previous reporting managers as a nested serialized field."""
        previous_reporting = obj.reporting_history.get("previous", [])
        serialized_data = []
        for item in previous_reporting:
            employee_id = item.get("id")
            if employee_id:
                try:
                    employee = Employee.objects.get_employee_by_id(employee_id)
                    serialized_data.append(
                        HistorySerializer(
                            History.get_object_from_dict(item),
                            context={
                                "data_type": HistoryType.REPORTING_TO,
                                "employee_data": EmployeeSerializer(employee).data,
                            },
                        ).data
                    )
                except Employee.DoesNotExist:
                    serialized_data.append(None)
        return serialized_data

    def get_addresses(self, obj):
        return AddressSerializer(obj.addresses, many=True).data

    def get_iqama_documents(self, obj):
        """
        This function is related to  { iqama_documents = ( serializers.SerializerMethodField() ) }
        It fetches all media attached to the particular employee with media type IQAMA.

        """
        from jobs.serializers import MediaBasicSerializer

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.id,
            media_type=MediaType.IQAMA.value,
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data

    def get_passport_documents(self, obj):
        """
        This function is related to  { passport_documents = ( serializers.SerializerMethodField() ) }
        It fetches all media attached to the particular employee with media type PASSPORT.

        """
        from jobs.serializers import MediaBasicSerializer

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.id,
            media_type=MediaType.PASSPORT.value,
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        from users.serializers import AddressSerializer, SkillSerializer

        representation["skills"] = (
            SkillSerializer(instance.skills, many=True).data
            if instance.skills
            else None
        )

        return representation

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


class EmployeeRegistrationSerializer(serializers.ModelSerializer):
    skills = serializers.CharField(required=False)
    addresses = serializers.SerializerMethodField()
    iqama_documents = serializers.SerializerMethodField()
    passport_documents = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id",
            "base_salary",
            "payment_type",
            "payment_type_additional_pay",
            "designation",
            "reporting_to",
            "effective_date",
            "iqama_number",
            "iqama_issue_date",
            "iqama_expiry_date",
            "passport_number",
            "passport_issue_date",
            "passport_expiry_date",
            "shifts",
            "skills",
            "addresses",
            "nationality",
            "joining_date",
            "emergency_phone_number",
            "iqama_documents",
            "passport_documents",
            "employee_code",
        ] + CommonUserFieldsMixin.common_fields

    def create(self, validated_data):
        validated_data["username"] = validated_data["phone_number"]
        skills = json.loads(validated_data.pop("skills"))

        employee = Employee.objects.create_employee(**validated_data)
        employee.skills.set(skills)
        return employee

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["skills"] = (
            SkillSerializer(instance.skills, many=True).data
            if instance.skills
            else None
        )

        return representation

    def get_addresses(self, obj):
        return AddressSerializer(obj.addresses, many=True).data

    def get_iqama_documents(self, obj):
        """
        This function is related to  { iqama_documents = ( serializers.SerializerMethodField() ) }
        It fetches all media attached to the particular employee with media type IQAMA.
        """
        from jobs.serializers import MediaBasicSerializer

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.id,
            media_type=MediaType.IQAMA.value,
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data

    def get_passport_documents(self, obj):
        """
        This function is related to  { passport_documents = ( serializers.SerializerMethodField() ) }
        It fetches all media attached to the particular employee with media type PASSPORT.

        """
        from jobs.serializers import MediaBasicSerializer

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.id,
            media_type=MediaType.PASSPORT.value,
        )
        serializer = MediaBasicSerializer(media, many=True)
        return serializer.data


class EmployeeBasicSerializer(serializers.ModelSerializer):

    class Meta:
        model = Employee
        fields = [
            "id",
        ] + CommonUserFieldsMixin.common_fields
