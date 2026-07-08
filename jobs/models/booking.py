from datetime import date
from django.utils.timezone import now

from django.db import models
from django.forms import ValidationError
from django.core.validators import MinValueValidator

from users.models.timestamp import Timestamp
from .job import Job


class Booking(Timestamp):
    """
    Model to represent booking of a job
    """

    job = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="booking")
    scheduled_time = models.TimeField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    estimated_completed_hours = models.IntegerField(
        null=True, blank=True, default=0, validators=[MinValueValidator(0)]
    )
    date = models.DateField()

    def clean(self):
        if self.date < now().date():
            raise ValidationError({"date": "Date cannot be in the past."})
        if self.end_time and self.start_time >= self.end_time:
            raise ValidationError(
                f"Invalid booking time: Start time {self.start_time} must be before end time {self.end_time}."
            )

        return super().clean()

    def __str__(self):
        return f"{self.job} - {self.date} {self.start_time} - {self.end_time}"
