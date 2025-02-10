from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import serializers

from users.enums import HistoryType
from users.models import Employee
from users.serializers.history_serializer import HistorySerializer
from users.serializers.skill_serializer import SkillSerializer
from users.utils import CommonUserFieldsMixin, History
from users.models import Skill


load_dotenv(override=True)


class EmployeeSerializer(serializers.ModelSerializer):
    """
    Serializer for the employee model.
    """

    current_designation = serializers.SerializerMethodField()
    previous_designations = serializers.SerializerMethodField()
    current_reporting_to = serializers.SerializerMethodField()
    previous_reporting_to = serializers.SerializerMethodField()
    current_effective_date = serializers.SerializerMethodField(allow_null=True)
    previous_effective_date = serializers.SerializerMethodField(allow_null=True)

    class Meta:
        model = Employee
        fields = [
            "id",
            "base_salary",
            "designation",
            "reporting_to",
            "current_designation",
            "previous_designations",
            "current_reporting_to",
            "previous_reporting_to",
            "iqama_number",
            "iqama_expiry_date",
            "effective_date",
            "current_effective_date",
            "previous_effective_date",
            "skills",
            "shifts",
        ] + CommonUserFieldsMixin.common_fields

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


class EmployeeRegistrationSerializer(serializers.ModelSerializer):
    skills = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.all(), many=True, required=False
    )

    class Meta:
        model = Employee
        fields = [
            "id",
            "base_salary",
            "designation",
            "reporting_to",
            "effective_date",
            "iqama_number",
            "iqama_expiry_date",
            "shifts",
            "skills",
        ] + CommonUserFieldsMixin.common_fields

    def validate(self, attrs):
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for employees."}
            )
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data["username"] = validated_data["phone_number"]
        skills = validated_data.pop("skills")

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
