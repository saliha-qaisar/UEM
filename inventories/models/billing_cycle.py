from django.db import models
from django.core.exceptions import ValidationError
from users.models.timestamp import Timestamp
from inventories.models import Vendor
from inventories.enums import CYCLE_TYPE_CHOICES


class BillingCycle(Timestamp):
    """
    Model representing a billing cycle.
    """

    vendor = models.ForeignKey(
        Vendor, on_delete=models.CASCADE, related_name="billing_cycles"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    type = models.CharField(max_length=100, choices=CYCLE_TYPE_CHOICES)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):

        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(
                {
                    "end_date": "End date must be after the start date.",
                }
            )

        super().clean()

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
