from django.db import models
from django.core.validators import MinValueValidator
from datetime import date

from django.forms import ValidationError
from users.models import Timestamp, Client
from .subscription import Subscription


class Subscriber(Timestamp):
    """
    Model to represent  SUbscription

    """

    subscription = models.ForeignKey(
        Subscription, on_delete=models.CASCADE, related_name="subscribers"
    )
    client = models.ForeignKey(
        Client, on_delete=models.CASCADE, related_name="subscribers"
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

    def __str__(self):
        return (
            f"Subscription {self.subscription.name} of client {self.client.first_name}."
        )

    def clean(self):
        if self.ending_date < (self.subscribing_date or date.today()):
            raise ValidationError("Ending date must be after subscribing date.")
        if (
            self.ending_date < self.execution_date
            or self.execution_date < self.subscribing_date
        ):
            raise ValidationError(
                "Execution date must be between subscribing and ending date."
            )

        return super().clean()
