from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.vendor import Vendor


class Inventory(Timestamp):
    """
    Model representing a inventory.
    """

    vendor = models.OneToOneField(
        Vendor, on_delete=models.CASCADE, related_name="inventory"
    )

    class Meta:
        ordering = ["-created_at"]
