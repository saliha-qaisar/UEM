from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item import Item
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator


class ItemTurnover(Timestamp):
    """
    Model representing a item turnover.
    """

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='turnovers')
    start_date = models.DateField()
    end_date = models.DateField()
    turnover_rate = models.FloatField(default=0)
    average_inventory = models.FloatField(default=0)
    total_sales = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        """
        Validates that the start_date is not after the end_date.

        Raises:
            ValidationError: If the start_date is after the end_date.
        """

        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(
                {
                    "end_date": "End date must be after the start date.",
                }
            )

        super().clean()

    def save(self, *args, **kwargs):
        """
        Saves the ItemTurnover instance to the database, first performing full validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails.
        """

        self.full_clean()
        super().save(*args, **kwargs)
