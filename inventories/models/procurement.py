from django.db import models
from users.models.timestamp import Timestamp
from inventories.enums import PROCUREMENT_STATUS_CHOICES


class Procurement(Timestamp):
    """
    Model representing a procurement.
    """

    date = models.DateField()
    department = models.CharField(max_length=100)
    status = models.CharField(max_length=100, choices=PROCUREMENT_STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]
