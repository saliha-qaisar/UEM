from django.db import models
from users.models.timestamp import Timestamp
from rest_framework.exceptions import ValidationError
from inventories.models.item_instance import ItemInstance
from inventories.models.inventory_request import InventoryRequest
from inventories.models.manager import ItemAssignmentManager
from inventories.enums import ItemAssignmentStatus, ITEM_ASSIGNMENT_STATUS_CHOICES
from inventories.models.status_history_mixin import StatusHistoryMixin
from jobs.enums import RefundPaymentStatus, REFUND_PAYMENT_STATUS_CHOICES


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

    refund_status = models.CharField(
        max_length=40,
        choices=REFUND_PAYMENT_STATUS_CHOICES,
        default=RefundPaymentStatus.NOT_REQUESTED.value,
    )
    objects = ItemAssignmentManager()

    class Meta:
        ordering = ["-created_at"]
        unique_together = ["inventory_request", "item_instance"]

    def __str__(self):
        return f"ID: {self.id} - IR: {self.inventory_request.id} - Type: {self.item_instance.batch.item.name} - Status: {self.status}"
