from rest_framework import serializers
from users.models.payroll_stats import PayrollStats


class PayrollStatsSerializer(serializers.ModelSerializer):
    """
    Serializer for PayrollStats model - handles all CRUD operations
    """

    class Meta:
        model = PayrollStats
        fields = [
            'id',
            'calculation_date',
            'payroll_type',
            'no_of_records',
            'total_paid',
            'total_unpaid',
            'total_payable',
        ]
        read_only_fields = [
            'id',
        ]

    def validate(self, data):
        """
        Validate payroll stats data
        """
        # Validate that total_payable equals total_paid + total_unpaid
        total_paid = data.get('total_paid', 0)
        total_unpaid = data.get('total_unpaid', 0)
        total_payable = data.get('total_payable', 0)

        if total_payable != (total_paid + total_unpaid):
            raise serializers.ValidationError(
                f"Total payable ({total_payable}) must equal total paid ({total_paid}) + total unpaid ({total_unpaid})"
            )

        return data
