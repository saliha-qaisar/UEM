from rest_framework import serializers
from users.models.payroll import Payroll
from users.serializers.employee_serializer import EmployeeSerializer
from users.models.payroll import PayrollStatus


class PayrollSerializer(serializers.ModelSerializer):
    """
    Serializer for Payroll model.
    Handles CRUD operations and ensures unique payroll per employee/date.
    """

    employee_details = EmployeeSerializer(source="employee", read_only=True)
    coordinator_name = serializers.SerializerMethodField(read_only=True)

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
            "payment_reference",
            "coordinator_name",
        ]

    read_only_fields = [
        "id",
        "employee_details",
        "payroll_type",
        "coordinator_name",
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

    def get_coordinator_name(self, obj):
        try:
            if obj.status == PayrollStatus.PAID.value:
                paid_status = (
                    obj.status_history.filter(status=PayrollStatus.PAID.value) #new commit
                    .select_related('changed_by')
                    .order_by('-created_at')
                    .first()
                )
                if paid_status and paid_status.changed_by:
                    return f"{paid_status.changed_by.first_name} {paid_status.changed_by.last_name}"
            last_status = (
                obj.status_history.select_related('changed_by')
                .order_by('-created_at')
                .first()
            )
            if last_status and last_status.changed_by:
                return f"{last_status.changed_by.first_name} {last_status.changed_by.last_name}"
            return None
        except Exception as e:
            return None
