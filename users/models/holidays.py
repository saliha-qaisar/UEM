from jobs.models.calendar import Calendar
from django.db import models
from users.models import Timestamp
from users.enums import LeavesTypesStatus, LEAVES_TYPE_STATUS_CHOICES


class Holidays(Timestamp):
    """
    Model representing configurable Public Holidays .
    """

    name = models.CharField(max_length=250, null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=250,
        choices=LEAVES_TYPE_STATUS_CHOICES,
        default=LeavesTypesStatus.ACTIVE.value,
    )
    calendar = models.ForeignKey(
        Calendar,
        on_delete=models.CASCADE,
        related_name="holidays",
    )
