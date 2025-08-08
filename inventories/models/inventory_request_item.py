from django.core.validators import MinValueValidator
from django.db import models

from inventories.enums import INVENTORY_REQUEST_STATUS_CHOICES, InventoryRequestStatus
from inventories.models.inventory_request import InventoryRequest
from inventories.models.item import Item
from inventories.models.status_history_mixin import StatusHistoryMixin
from users.models.coordinator import Coordinator
from users.models.timestamp import Timestamp


class InventoryRequestItem(Timestamp, StatusHistoryMixin):
    """
    Model representing an inventory request submitted by a worker for a job.
    """

    inventory_request = models.ForeignKey(
        InventoryRequest,
        on_delete=models.CASCADE,
        related_name="inventory_request_items",
    )

    item = models.ForeignKey(
        Item, on_delete=models.CASCADE, related_name="inventory_request_items"
    )
    quantity = models.PositiveIntegerField(default=1)
    accepted_quantity = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        choices=INVENTORY_REQUEST_STATUS_CHOICES,
        default=InventoryRequestStatus.PENDING_PAYMENT.value,
    )
    sale_price = models.FloatField(default=0, validators=[MinValueValidator(0.0)])
    approved_by = models.ForeignKey(
        Coordinator,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_inventory_requests",
    )

    class Meta:
        unique_together = ["inventory_request", "item"]

    def clean(self):

        if self.quantity > self.item.get_quantity():
            raise ValueError(
                "Requested quantity cannot be greater than available quantity"
            )

        if self.accepted_quantity > self.quantity:
            raise ValueError(
                "Accepted quantity cannot be greater than requested quantity"
            )
        return super().clean()

    def __str__(self):
        return f"Request {self.inventory_request.id} - Instance: {self.item.id} - Status: {self.status}"
