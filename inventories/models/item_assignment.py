from django.db import models
from rest_framework.exceptions import ValidationError

from inventories.enums import ITEM_ASSIGNMENT_STATUS_CHOICES, ItemAssignmentStatus
from inventories.models.inventory_request import InventoryRequest
from inventories.models.item_instance import ItemInstance
from inventories.models.manager import ItemAssignmentManager
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models.timestamp import Timestamp


class ItemAssignment(Timestamp, StatusHistoryMixin):
    """
    Model representing a item assignment.
    """

    inventory_request = models.ForeignKey(
        InventoryRequest,
        on_delete=models.CASCADE,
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
        unique_together = ["inventory_request", "item_instance"]
