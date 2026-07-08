import json
import re
from datetime import date, datetime

from django.contrib.contenttypes.fields import GenericRelation
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django_countries.fields import CountryField
from phonenumber_field.modelfields import PhoneNumberField

from jobs.utils.calendar_utility import create_calendar_for_employee
from jobs.utils.shift_utility import (
    add_shifts_for_effective_date,
    convert_shifts_to_24_hour_format,
)
from users.constants.user import get_time_table
from notifications.utils.push_notification_utils import (
    push_notification_to_coordinators,
)
from users.enums import (
    EMPLOYEE_PAYMENT_TYPE_CHOICES,
    EMPLOYEE_TYPE_CHOICES,
    EmployeePaymentType,
    EmployeeType,
)
from users.enums.user_status import UserStatus
from users.models.designation import Designation
from users.models.managers import EmployeeManager
from users.models.user import BaseUser
from users.utils import History


def validate_iqama_number(value):
    """
    Custom validator to ensure the iqama number is exactly
    10 numeric characters.
    """

    if not 10 <= len(str(value)) <= 15:
        raise ValidationError("Iqama Number must be in a range of 10-15 digits.")


def validate_iqama_expiry_date(value):
    """
    Custom validator to ensure the iqama_expiry_date is not in the past.
    """
    if value < date.today():
        raise ValidationError("Iqama expiry date cannot be in the past.")


def validate_passport_number(value):
    """
    Custom validator to ensure the passport number is alphanumeric
    and between 6 to 9 characters.
    """
    value_str = str(value)

    if not 6 <= len(value_str) <= 9:
        raise ValidationError("Passport Number must be between 6 and 9 characters.")

    if not re.match("^[A-Za-z0-9]+$", value_str):
        raise ValidationError(
            "Passport Number must be alphanumeric (letters and numbers only)."
        )


def validate_passport_expiry_date(value):
    """
    Custom validator to ensure the passport_expiry_date is not in the past.
    """
    if value < date.today():
        raise ValidationError("Passport expiry date cannot be in the past.")


def validate_issue_date(value):
    """
    Custom validator to ensure the issue date is not in the future.
    """
    if value > date.today():
        raise ValidationError("Issue date cannot be in the future.")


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
    payment_type = models.CharField(
        max_length=30,
        choices=EMPLOYEE_PAYMENT_TYPE_CHOICES,
        default=EmployeePaymentType.MONTHLY,
    )
    base_salary = models.FloatField(
        null=True, blank=True, default=0.0, validators=[MinValueValidator(0)]
    )
    payment_type_additional_pay = models.FloatField(
        null=True, blank=True, default=0.0, validators=[MinValueValidator(0)]
    )
    effective_date = models.DateField(null=True, blank=True)
    effective_date_history = models.JSONField(
        default=History.default_history, null=True, blank=True
    )
    employee_code = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
    )
    iqama_number = models.CharField(
        max_length=50,
        unique=True,
        null=True,
        blank=True,
    )
    iqama_issue_date = models.DateField(
        null=True,
        blank=True,
    )
    iqama_expiry_date = models.DateField(
        null=True,
        blank=True,
    )
    passport_number = models.CharField(
        max_length=50,
        unique=True,
        null=True,
        blank=True,
    )
    passport_issue_date = models.DateField(
        null=True,
        blank=True,
    )
    passport_expiry_date = models.DateField(
        null=True,
        blank=True,
    )
    shifts = models.JSONField(default=get_time_table)
    last_live_logtitiude = models.FloatField(default=0.0)
    last_live_latitude = models.FloatField(default=0.0)
    nationality = CountryField(blank=True, null=True)
    joining_date = models.DateField(null=True, blank=True)
    emergency_phone_number = PhoneNumberField(max_length=250, blank=True, null=True)
    GenericRelation("jobs.Media", related_query_name="employee")

    objects = EmployeeManager()

    class Meta:
        verbose_name = "Employee"
        verbose_name_plural = "Employees"
        db_table = "employee"
        constraints = [
            models.UniqueConstraint(
                fields=["iqama_number"],
                condition=~Q(iqama_number__in=[None, ""]),
                name="unique_iqama_number_not_null_or_empty",
            ),
            models.UniqueConstraint(
                fields=["passport_number"],
                condition=~Q(passport_number__in=[None, ""]),
                name="unique_passport_number_not_null_or_empty",
            ),
        ]

    def __str__(self):
        """
        String representation of the Employee object.
        Includes the name, category type, and all associated skills.
        """
        skill_names = ", ".join(
            self.skills.values_list("name", flat=True)
        )  # Fetch skill names
        return f"{self.first_name} - {self.phone_number} -  (Skills: {skill_names})"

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
            current_history.end_date = datetime.today()
            history["previous"].append(current_history.to_dict())

        history["current"] = History(
            id=new_id, start_date=datetime.today(), end_date=None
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

        new_date = datetime.combine(
            datetime.strptime(new_id, "%Y-%m-%d").date(), datetime.now().time()
        )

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

        if self.__class__.__name__ != "ServiceProvider":
            if self.employee_code is None or self.employee_code == "":
                raise ValidationError("Please add employee code")
            if self.iqama_number == None or self.iqama_number == "":
                raise ValidationError("Please Add iqama number")
            if self.iqama_issue_date == None or self.iqama_issue_date == "":
                raise ValidationError("Please Add iqama issue date")
            if self.iqama_expiry_date == None or self.iqama_expiry_date == "":
                raise ValidationError("Please Add iqama expiry date")
            if self.passport_number == None or self.passport_number == "":
                raise ValidationError("Please Add iqama number")
            if self.passport_issue_date == None or self.passport_issue_date == "":
                raise ValidationError("Please Add iqama issue date")
            if self.passport_expiry_date == None or self.passport_expiry_date == "":
                raise ValidationError("Please Add iqama expiry date")
            if not self.nationality:
                raise ValidationError("Please add nationality")
            if not self.joining_date:
                raise ValidationError("Please add joining date")
            if not self.emergency_phone_number:
                raise ValidationError("Please add Emergency phone number")

        if self.effective_date == None or self.shifts == []:
            raise ValidationError("Please Add shifts in proper format")

        if self.payment_type == EmployeePaymentType.MONTHLY and (
            self.base_salary == None or self.base_salary == 0
        ):
            raise ValidationError("Please Add Base salary for monthly employee")

        elif self.payment_type == EmployeePaymentType.PERCENTAGE_PER_JOB and (
            self.payment_type_additional_pay == None
            or self.payment_type_additional_pay == 0
        ):
            raise ValidationError(
                "Please Add additional pay/percentage according to selected  payment type"
            )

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
        self.full_clean()
        creation = True
        status_changed_to_active = False

        if self.pk:
            creation = False
            previous_instance = Employee.objects.get_employee_by_id(self.pk)
            if isinstance(self.effective_date, str):
                self.effective_date = datetime.strptime(
                    self.effective_date, "%Y-%m-%d"
                ).date()
            if isinstance(self.joining_date, str):
                self.joining_date = datetime.strptime(
                    self.joining_date, "%Y-%m-%d"
                ).date()
            if isinstance(self.shifts, str):
                self.shifts = json.loads(self.shifts)
            if (
                previous_instance.status != self.status
                and self.status == UserStatus.ACTIVE.value
            ):
                status_changed_to_active = True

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
            if (
                previous_instance.effective_date != self.effective_date
                or previous_instance.shifts != self.shifts
            ):
                self.effective_date_history = self.update_effective_date_history(
                    self.effective_date_history,
                    self.effective_date.isoformat() if self.effective_date else None,
                    self.shifts if self.shifts else None,
                )

        else:
            if self.__class__.__name__ != "ServiceProvider":
                validate_iqama_expiry_date(self.iqama_expiry_date)
                validate_iqama_number(self.iqama_number)
                validate_passport_number(self.passport_number)
                validate_passport_expiry_date(self.passport_expiry_date)
                validate_issue_date(self.passport_issue_date)
                validate_issue_date(self.iqama_issue_date)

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

            if status_changed_to_active:
                print("Sending notiifcation for activation")
                push_notification_to_coordinators(
                    title=(
                        "Worker Activated"
                        if self.__class__.__name__ != "ServiceProvider"
                        else "Service Provider Activated"
                    ),
                    message=(
                        f"{self.first_name} is now active and available for jobs"
                        if self.__class__.__name__ != "ServiceProvider"
                        else f"{self.company_name} is now active and available for jobs"
                    ),
                    type=(
                        "WORKER_ACTIVE "
                        if self.__class__.__name__ != "ServiceProvider"
                        else "SERVICE_PROVIDER_ACTIVE"
                    ),
                    data_id=self.id,
                )

            if creation or (
                not (self.shifts is None or self.shifts == [] or self.shifts == "{}")
            ):
                create_calendar_for_employee(
                    self,
                    start_month=effective_date.month,
                    start_year=effective_date.year,
                )
                shifts_con = convert_shifts_to_24_hour_format(shifts_dict=self.shifts)
                add_shifts_for_effective_date(self, effective_date, shifts_con)
        except Exception as e:
            if creation and self.id:
                self.delete()

            raise ValidationError(str(e))
