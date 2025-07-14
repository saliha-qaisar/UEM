from django.core.exceptions import ValidationError
from django.db import models

from inventories.enums import DISPUTE_STATUS_CHOICES
from inventories.models.inventory_invoice import InventoryInvoice
from users.models.timestamp import Timestamp


class InventoryDispute(Timestamp):
    """
    Model representing a inventory dispute.
    """

    inventory_invoice = models.ForeignKey(
        InventoryInvoice, on_delete=models.CASCADE, related_name="disputes"
    )
    dispute_date = models.DateField()
    dispute_reason = models.TextField()
    dispute_status = models.CharField(
        max_length=100,
        choices=DISPUTE_STATUS_CHOICES,
        default=DISPUTE_STATUS_CHOICES[0][0],
    )
    resolution_date = models.DateField(null=True, blank=True)
    resolution_reason = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        """
        Validate the dispute dates.

        Raises a ValidationError if the resolution date is not after the dispute date.

        """
        if (
            self.dispute_date
            and self.resolution_date
            and self.dispute_date > self.resolution_date
        ):
            raise ValidationError(
                {
                    "resolution_date": "Resolution date must be after the dispute date.",
                }
            )

        super().clean()

    def save(self, *args, **kwargs):
        """
        Saves the inventory dispute instance to the database, first performing custom validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails.
        """
        self.full_clean()
        super().save(*args, **kwargs)
