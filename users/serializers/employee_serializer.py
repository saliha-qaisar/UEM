from datetime import date
import json
import re
from django.forms import ValidationError
from dotenv import load_dotenv
from rest_framework import serializers

from users.enums import HistoryType
from users.models import Employee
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
    designation = serializers.CharField(max_length=255, required=False)
    reporting_to = serializers.IntegerField(required=False)
    iqama_number = serializers.CharField(max_length=10, required=False)
    iqama_expiry_date = serializers.DateField(required=False)
    effective_date = serializers.DateField(required=False)

    current_designation = serializers.SerializerMethodField()
    previous_designations = serializers.SerializerMethodField()
    current_reporting_to = serializers.SerializerMethodField()
    previous_reporting_to = serializers.SerializerMethodField()
    current_effective_date = serializers.SerializerMethodField(allow_null=True)
    previous_effective_date = serializers.SerializerMethodField(allow_null=True)
    skills = serializers.CharField(required=False)
    shifts = serializers.JSONField(required=False)
    email = serializers.EmailField(required=False)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    phone_number = serializers.CharField(required=True)
    profile_picture = serializers.ImageField(required=False, allow_null=True)
    date_of_birth = serializers.DateField(required=False)
    gender = serializers.CharField(required=False)
    status = serializers.CharField(required=False)

    def validate_iqama_expiry_date(self, value):
        if value and value < date.today():
            raise serializers.ValidationError(
                "Iqama expiry date cannot be in the past."
            )
        return value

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

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        from users.serializers import SkillSerializer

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
            "iqama_expiry_date",
            "shifts",
            "skills",
        ] + CommonUserFieldsMixin.common_fields

    def validate_iqama_expiry_date(self, value):
        if value and value < date.today():
            raise serializers.ValidationError(
                "Iqama expiry date cannot be in the past."
            )
        return value

    def validate_iqama_number(self, value):
        if not re.fullmatch(r"\d{10}", value):
            raise serializers.ValidationError("Iqama number must be exactly 10 digits.")
        return value

    def validate(self, attrs):
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for employees."}
            )
        return super().validate(attrs)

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


class EmployeeBasicSerializer(serializers.ModelSerializer):

    class Meta:
        model = Employee
        fields = [
            "id",
            "skills",
        ] + CommonUserFieldsMixin.common_fields
