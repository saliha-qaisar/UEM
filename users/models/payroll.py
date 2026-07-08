from django.core.validators import MinValueValidator
from django.db import models

from inventories.models.status_history_mixin import StatusHistoryMixin
from users.enums.payroll_status import PAYROLL_STATUS_CHOICES, PayrollStatus
from users.models.employee import Employee
from users.models.timestamp import Timestamp
from users.enums import PAYROLL_TYPE_CHOICES, PayrollType, UserTypes


class Payroll(StatusHistoryMixin, Timestamp):
    """
    Stores calculated payroll data for employees or service providers.
    """

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="payrolls",
        help_text="Employee or Service Provider for whom payroll is calculated",
    )

    payroll_type = models.CharField(
        max_length=30,
        choices=PAYROLL_TYPE_CHOICES,
        blank=True,
        help_text="Type of payroll represents",
    )

    calculation_date = models.DateField(
        help_text="Start date for payroll calculation period"
    )

    bonus = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0)],
        help_text="Bonus amount",
    )

    deduction = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0)],
        help_text="Total deduction amount",
    )

    gross_salary = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        help_text="Gross salary (base salary + bonus)",
    )

    net_salary = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        help_text="Net salary after deductions",
    )

    labour_count = models.IntegerField(
        validators=[MinValueValidator(0)],
        help_text="Labour count (days/hours/jobs based on payment type)",
    )

    job_details = models.JSONField(
        default=dict,
        help_text="Detailed job breakdown (job ID, rate, commission, etc.)",
    )

    payment_reference = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Optional reference number for payment transaction",
    )

    status = models.CharField(
        max_length=20,
        choices=PAYROLL_STATUS_CHOICES,
        default=PayrollStatus.UNPAID.value,
        help_text="Payroll status",
    )

    class Meta:
        db_table = "users_payroll"
        ordering = ["-calculation_date"]
        unique_together = ["employee", "calculation_date"]
        indexes = [
            models.Index(fields=["employee", "calculation_date"]),
            models.Index(fields=["status"]),
            models.Index(fields=["calculation_date"]),
        ]

    def __str__(self):
        return f"Payroll for {self.employee.get_full_name()} - {self.calculation_date} ({self.status})"

    @property
    def is_processed(self):
        """Check if payroll has been processed (paid)."""
        return self.status == PayrollStatus.PAID.value

    @property
    def can_be_modified(self):
        """Check if payroll can still be modified."""
        return self.status == PayrollStatus.UNPAID.value

    def save(self, *args, **kwargs):
        """Auto-set payroll_type based on employee type."""
        if self.employee:
            if self.employee._get_user_type() == UserTypes.SERVICE_PROVIDER:
                self.payroll_type = PayrollType.Service_Provider_Payroll.value
            elif self.employee._get_user_type() == UserTypes.EMPLOYEE:
                self.payroll_type = PayrollType.Employee_Payroll.value

        super().save(*args, **kwargs)
