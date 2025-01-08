from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item import Item
from users.models import Employee


class ItemAssignment(Timestamp):
    """
    Model representing a item assignment.
    """

    # TODO: add job field
    employee = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, related_name="assigned_items"
    )
    item = models.ForeignKey(
        Item, on_delete=models.CASCADE, related_name="assigned_items"
    )
    assigned_on = models.DateTimeField(auto_now_add=True)
    is_system = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
