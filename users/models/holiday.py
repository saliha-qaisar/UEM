from datetime import date

from django.db import models
from django.forms import ValidationError

from jobs.models.calendar import Calendar
from users.enums import LEAVES_TYPE_STATUS_CHOICES, LeavesTypesStatus
from users.models.timestamp import Timestamp


class Holiday(Timestamp):
    """
    Model representing configurable Public Holidays .
    """

    name = models.CharField(max_length=250)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=250,
        choices=LEAVES_TYPE_STATUS_CHOICES,
        default=LeavesTypesStatus.ACTIVE.value,
    )
    calendar = models.ManyToManyField(
        Calendar,
        related_name="holidays",
        blank=True,
        help_text="Select calendar for this holiday",
    )

    class Meta:
        ordering = ["start_date"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.start_date <= date.today() or self.end_date <= date.today():
            raise ValidationError("Cannot create holiday in past")

        if self.start_date > self.end_date:
            raise ValidationError("Start date should be less than end date")

        return super().clean()

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
