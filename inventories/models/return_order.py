from django.core.validators import MinValueValidator
from django.db import models

from inventories.enums import REQUEST_CHOICES, RequestStatus
from users.models.timestamp import Timestamp


class ReturnOrder(Timestamp):
    """
    Model representing a return order.
    """

    order_date = models.DateField()
    status = models.CharField(
        max_length=100, choices=REQUEST_CHOICES, default=RequestStatus.PENDING
    )
    total_amount = models.FloatField(validators=[MinValueValidator(0)])

    class Meta:
        ordering = ["-created_at"]
