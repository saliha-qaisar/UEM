from django.db import models
from users.models.timestamp import Timestamp
from rest_framework.exceptions import ValidationError
from inventories.models.item_instance import ItemInstance
from inventories.models.manager import ItemAssignmentManager
from users.models import Employee
from jobs.models import Job
from inventories.enums import ItemAssignmentStatus, ITEM_ASSIGNMENT_STATUS_CHOICES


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
    assigned_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=40,
        choices=ITEM_ASSIGNMENT_STATUS_CHOICES,
        default=ItemAssignmentStatus.ASSIGNED.value,
    )

    objects = ItemAssignmentManager()

    class Meta:
        ordering = ["-created_at"]
