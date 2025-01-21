from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import serializers

from users.enums import HistoryType
from users.models import Employee
from users.serializers.history_serializer import HistorySerializer
from users.utils import History, generate_and_cached_otp, send_otp

load_dotenv()

class EmployeeSerializer(serializers.ModelSerializer):
    """
    Serializer for the employee model.
    """

    current_designation = serializers.SerializerMethodField()
    previous_designations = serializers.SerializerMethodField()
    current_reporting_to = serializers.SerializerMethodField()
    previous_reporting_to = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "profile_picture",
            "date_of_birth",
            "gender",
            "base_salary",
            "designation",
            "reporting_to",
            "current_designation",
            "previous_designations",
            "current_reporting_to",
            "previous_reporting_to"
        ]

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


class EmployeeRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = [
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "profile_picture",
            "date_of_birth",
            "gender",
            "base_salary",
            "designation",
            "reporting_to"
        ]

    def validate(self, attrs):
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for employees."}
            )
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data["username"] = validated_data["phone_number"]

        return Employee.objects.create_employee(**validated_data)


class EmployeeLoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    
    def validate(self, attrs):
        phone_number = attrs.get('phone_number')

        if not attrs.get('phone_number'):
            raise serializers.ValidationError({'phone_number': 'Phone number is required for employees.'})

        employee = Employee.objects.get_employee_by_phone_number(phone_number)

        if employee:
            cached_otp = cache.get(f'otp_{phone_number}')

            if cached_otp:
                return {
                    "phone_number": phone_number,
                    "message": "OTP is still valid. Please use the existing OTP."
                }
            
            otp = generate_and_cached_otp(phone_number)
            send_otp(phone_number, otp)
            return {
                "phone_number": phone_number,
                "message": "OTP send successfully"
            }

        raise serializers.ValidationError("Employee not found")
