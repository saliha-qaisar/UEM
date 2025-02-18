from datetime import date, datetime, timezone
import json

from django.core.exceptions import ValidationError
from django.db import models

from jobs.utils.calendar_utility import create_calendar_for_employee
from jobs.utils.shift_utility import (
    add_shifts_for_effective_date,
    convert_shifts_to_24_hour_format,
)
from users.enums.employee_type import EMPLOYEE_TYPE_CHOICES, EmployeeType

from users.models import Employee
from users.utils import History
from django.core.validators import MinValueValidator

from users.constants.user import get_time_table


class ServiceProvider(Employee):
    company_name = models.CharField(max_length=100, unique=True)
    company_registration_number = models.CharField(max_length=100, unique=True)
    vat_number = models.CharField(max_length=100, unique=True)
    iban_number = models.CharField(max_length=100, unique=True)
    workload_limit = models.IntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "Service Provider"
        verbose_name_plural = "Service Providers"

    def __str__(self):
        return self.company_name

    def clean(self) -> None:
        pass

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        super().save(*args, **kwargs)
