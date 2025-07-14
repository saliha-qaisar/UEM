from datetime import date

from django.core.validators import MinValueValidator
from django.db import models
from django.forms import ValidationError

from users.models.client import Client
from users.models.timestamp import Timestamp

from .plan import Plan


class Subscription(Timestamp):
    """
    Model to represent  SUbscription

    """

    plan = models.ForeignKey(
        Plan, on_delete=models.CASCADE, related_name="subscription"
    )
    client = models.ForeignKey(
        Client, on_delete=models.CASCADE, related_name="subscription"
    )
    # TODO: Add API Partners and Partners
    subscribing_date = models.DateField(auto_now_add=True)
    ending_date = models.DateField(
        validators=[MinValueValidator(limit_value=date.today)]
    )
    is_active = models.BooleanField(default=True)
    execution_date = models.DateField(
        validators=[MinValueValidator(limit_value=date.today)]
    )

    class Meta:
        unique_together = ("plan", "client")

    def __str__(self):
        return (
            f"Subscription  Plan {self.plan.name} of client {self.client.first_name}."
        )

    def clean(self):
        if self.ending_date < (self.subscribing_date or date.today()):
            raise ValidationError("Ending date must be after subscribing date.")
        if self.ending_date < self.execution_date or self.execution_date < (
            self.subscribing_date or date.today()
        ):
            raise ValidationError(
                "Execution date must be between subscribing and ending date."
            )

        return super().clean()
