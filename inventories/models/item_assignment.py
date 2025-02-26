from django.db import models
from users.models.timestamp import Timestamp
from rest_framework.exceptions import ValidationError
from inventories.models.item_instance import ItemInstance
from inventories.models.manager import ItemAssignmentManager
from users.models import Employee
from jobs.models import Job


class ItemAssignment(Timestamp):
    """
    Model representing a item assignment.
    """

    job = models.ForeignKey(
        Job,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="assigned_items",
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_items",
    )
    item_instance = models.ForeignKey(
        ItemInstance, on_delete=models.CASCADE, related_name="assigned_items"
    )
    assigned_on = models.DateTimeField(auto_now_add=True)
    is_system = models.BooleanField(default=False)

    objects = ItemAssignmentManager()

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        """
        Validates that an ItemAssignment is assigned to only one of system, job, or employee.

        Raises:
            ValidationError: If an ItemAssignment is assigned to more than one of system, job, or employee.
        """

        assignment_fields = [self.employee, self.job, self.is_system]
        assigned_count = sum(bool(field) for field in assignment_fields)
        if assigned_count != 1:
            raise ValidationError(
                "An ItemAssignment must be assigned to only one of system, job, or employee."
            )

        super().clean()

    def save(self, *args, **kwargs):
        """
        Saves the item assignment instance to the database, first performing custom validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails.
        """
        self.clean()
        super().save(*args, **kwargs)
