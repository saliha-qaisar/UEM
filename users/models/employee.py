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
from users.models.designation import Designation
from users.models.managers import EmployeeManager
from users.models.user import BaseUser
from users.utils import History
from django.core.exceptions import ValidationError
import re
from users.constants.user import get_time_table


def validate_iqama_number(value):
    """
    Custom validator to ensure the iqama number is exactly
    10 numeric characters.
    """
    if not re.match(r"^\d{10}$", value):
        raise ValidationError("Iqama Number must be exactly 10 numeric digits.")


def validate_iqama_expiry_date(value):
    """
    Custom validator to ensure the iqama_expiry_date is not in the past.
    """
    if value < date.today():
        raise ValidationError("Iqama expiry date cannot be in the past.")


class Employee(BaseUser):
    """
    Model representing a employee, inheriting from the BaseUser model.
    """

    designation = models.ForeignKey(
        Designation, on_delete=models.SET_NULL, null=True, blank=True
    )
    reporting_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reportees",
    )
    reporting_history = models.JSONField(
        default=History.default_history, null=True, blank=True
    )
    designation_history = models.JSONField(
        default=History.default_history, null=True, blank=True
    )
    skills = models.ManyToManyField("Skill", related_name="employee_skills")
    type = models.CharField(
        max_length=30, choices=EMPLOYEE_TYPE_CHOICES, default=EmployeeType.FULL_TIME
    )
    base_salary = models.FloatField()
    per_job_pay = models.FloatField(null=True, blank=True)
    per_hour_pay = models.FloatField(null=True, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    effective_date_history = models.JSONField(
        default=History.default_history, null=True, blank=True
    )
    iqama_number = models.CharField(
        max_length=50,
        null=False,  # This makes the field not nullable
        blank=False,  # This makes the field required (cannot be blank)
        unique=True,  # This ensures the number is unique across the table
    )
    iqama_expiry_date = models.DateField(
        null=False, blank=False, default=date(2035, 12, 31)
    )
    shifts = models.JSONField(default=get_time_table)

    objects = EmployeeManager()

    class Meta:
        verbose_name = "Employee"
        verbose_name_plural = "Employees"

    def update_history(self, history, new_id):
        """
        Updates the history dictionary with the new_id as the new current history and the previous current history as the previous history.

        Args:
            history (dict): The history dictionary to be updated.
            new_id (int): The id of the new current history.

        Returns:
            dict: The updated history dictionary.
        """
        current_history = history.get("current")

        if current_history:
            current_history = History.get_object_from_dict(current_history)
            current_history.end_date = date.today()
            history["previous"].append(current_history.to_dict())

        history["current"] = History(
            id=new_id, start_date=date.today(), end_date=None
        ).to_dict()

        return history

    def update_effective_date_history(self, history, new_id, shifts):
        """
        Updates the history dictionary with the new_id as the new current history and the previous current history as the previous history.

        Args:
            history (dict): The history dictionary to be updated.
            new_id (int): The id of the new current history.

        Returns:
            dict: The updated history dictionary.
        """

        new_date = datetime.strptime(new_id, "%Y-%m-%d").date()
        current_history = history.get("current")

        if current_history:
            current_history = History.get_object_from_dict(current_history)
            current_history.end_date = new_date
            history["previous"].append(current_history.to_dict())

        history["current"] = History(
            id=shifts, start_date=new_date, end_date=None
        ).to_dict()

        return history

    def clean(self) -> None:
        """
        Performs custom validations on the employee's data.

        Raises:
            ValidationError: If any validation check fails, such as when the phone number is not present.
        """
        if self.effective_date == None or self.shifts == []:
            raise ValidationError("Please Add shifts in proper format")

        validate_iqama_number(self.iqama_number)
        validate_iqama_expiry_date(self.iqama_expiry_date)
        if self.reporting_to and self.reporting_to == self:
            raise ValidationError("A reporting_to cannot be its own reporting to.")

        if (
            self.reporting_to
            and self.reporting_to.reporting_to
            and self.reporting_to.reporting_to == self
        ):
            raise ValidationError(
                "A reporting_to to cannot be the reporting_to of its reporting_to."
            )
        super().clean()

    def save(self, *args, **kwargs) -> None:
        """
        Saves the employee instance to the database, first updating the designation history and reporting history if the designation or reporting_to has changed,
        and then performing custom validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails.
        """
        creation = True
        if self.pk:
            creation = False
            previous_instance = Employee.objects.get_employee_by_id(self.pk)
            if isinstance(self.effective_date, str):
                self.effective_date = datetime.strptime(
                    self.effective_date, "%Y-%m-%d"
                ).date()
            if isinstance(self.shifts, str):
                self.shifts = json.loads(self.shifts)

            if previous_instance.designation != self.designation:
                self.designation_history = self.update_history(
                    self.designation_history,
                    self.designation.id if self.designation else None,
                )

            if previous_instance.reporting_to != self.reporting_to:
                self.reporting_history = self.update_history(
                    self.reporting_history,
                    self.reporting_to.id if self.reporting_to else None,
                )
            if previous_instance.effective_date != self.effective_date:
                self.effective_date_history = self.update_effective_date_history(
                    self.effective_date_history,
                    self.effective_date.isoformat() if self.effective_date else None,
                    self.shifts if self.shifts else None,
                )

        else:
            if self.designation:
                self.designation_history = self.update_history(
                    self.designation_history, self.designation.id
                )
            if self.reporting_to:
                self.reporting_history = self.update_history(
                    self.reporting_history, self.reporting_to.id
                )
            if self.effective_date:
                self.effective_date_history = self.update_effective_date_history(
                    self.effective_date_history,
                    self.effective_date.isoformat(),
                    self.shifts,
                )
        try:
            effective_date = self.effective_date

            super().save()
            if creation or (
                not (self.shifts is None or self.shifts == [] or self.shifts == "{}")
            ):
                create_calendar_for_employee(self, month=effective_date.month)
                shifts_con = convert_shifts_to_24_hour_format(shifts_dict=self.shifts)
                add_shifts_for_effective_date(self, effective_date, shifts_con)
        except Exception as e:
            if creation and self.id:
                self.delete()

            raise ValidationError(
                f"An error occurred while creating the employee account.{str(e)}",
            )
