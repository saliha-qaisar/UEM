from django.core.validators import MinValueValidator
from django.db import models
from django.core.exceptions import ValidationError
from users.models.timestamp import Timestamp
from users.enums import PAYROLL_TYPE_CHOICES


class PayrollStats(Timestamp):
    """
    Model to store monthly payroll statistics for employees and service providers.
    Tracks aggregated payroll data for a specific month and payroll type.
    """

    calculation_date = models.DateField(help_text="Date to Keep Track of Payroll")

    payroll_type = models.CharField(
        max_length=30,
        choices=PAYROLL_TYPE_CHOICES,
        help_text="Type of payroll this stats represents",
    )

    no_of_records = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Total number of payroll records for this month and type",
    )

    total_paid = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0)],
        help_text="Total amount paid for this month and type",
    )

    total_unpaid = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0)],
        help_text="Total amount unpaid for this month and type",
    )

    total_payable = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0)],
        help_text="Total amount payable for this month and type",
    )

    class Meta:
        db_table = "users_payroll_stats"
        ordering = ["-calculation_date", "-created_at"]
        unique_together = ["calculation_date", "payroll_type"]
        indexes = [
            models.Index(fields=["calculation_date"]),
            models.Index(fields=["payroll_type"]),
            models.Index(fields=["calculation_date", "payroll_type"]),
        ]

    def __str__(self):
        return f"PayrollStats - {self.payroll_type} - {self.calculation_date.strftime('%Y-%m')}"
