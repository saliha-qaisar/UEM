from django.db import models
from django.core.validators import MinValueValidator
from users.models.timestamp import Timestamp
from inventories.enums import REQUEST_CHOICES, RequestStatus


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
