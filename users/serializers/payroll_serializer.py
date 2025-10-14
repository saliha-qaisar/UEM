from rest_framework import serializers
from users.models.payroll import Payroll
from users.serializers.employee_serializer import EmployeeSerializer


class PayrollSerializer(serializers.ModelSerializer):
    """
    Serializer for Payroll model.
    Handles CRUD operations and ensures unique payroll per employee/date.
    """

    employee_details = EmployeeSerializer(source="employee", read_only=True)

    class Meta:
        model = Payroll
        fields = [
            "id",
            "employee",
            "employee_details",
            "payroll_type",
            "calculation_date",
            "gross_salary",
            "net_salary",
            "bonus",
            "deduction",
            "labour_count",
            "job_details",
            "status",
        ]

    read_only_fields = [
        "id",
        "employee_details",
        "payroll_type",
    ]

    def validate(self, data):
        """
        Prevent duplicate payroll entries for same employee and date.
        """
        if self.instance is None:
            employee = data.get("employee")
            calculation_date = data.get("calculation_date")

            if employee and calculation_date:
                if Payroll.objects.filter(
                    employee=employee,
                    calculation_date=calculation_date,
                ).exists():
                    raise serializers.ValidationError(
                        f"Payroll already exists for {employee.get_full_name()} on {calculation_date}."
                    )
        return data
