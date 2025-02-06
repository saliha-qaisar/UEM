from datetime import date

from django.core.exceptions import ValidationError
from django.db import models

from users.enums.employee_type import EMPLOYEE_TYPE_CHOICES, EmployeeType
from users.models.designation import Designation
from users.models.managers import EmployeeManager
from users.models.user import BaseUser
from users.utils import History


class Employee(BaseUser):
    """
    Model representing a employee, inheriting from the BaseUser model.
    """

    designation = models.ForeignKey(Designation, on_delete=models.SET_NULL, null=True)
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
    primary_skill = models.ManyToManyField("Skill", related_name="primary_skill")
    secondary_skill = models.ManyToManyField(
        "Skill", blank=True, related_name="secondary_skills"
    )
    type = models.CharField(
        max_length=30, choices=EMPLOYEE_TYPE_CHOICES, default=EmployeeType.FULL_TIME
    )
    base_salary = models.FloatField()
    per_job_pay = models.FloatField(null=True, blank=True)
    per_hour_pay = models.FloatField(null=True, blank=True)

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

    def clean(self) -> None:
        """
        Performs custom validations on the employee's data.

        Raises:
            ValidationError: If any validation check fails, such as when the phone number is not present.
        """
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
        if self.pk:
            previous_instance = Employee.objects.get_employee_by_id(self.pk)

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
        else:
            if self.designation:
                self.designation_history = self.update_history(
                    self.designation_history, self.designation.id
                )
            if self.reporting_to:
                self.reporting_history = self.update_history(
                    self.reporting_history, self.reporting_to.id
                )

        self.full_clean()
        super(Employee, self).save(*args, **kwargs)
