from datetime import date, datetime
from django.db import models
from django.forms import ValidationError
from users.models import Employee, Timestamp
from .job_sub_category import JobSubcategory


class Slot(Timestamp):
    """
    Model to represent time slots for a specific sub-category, including employees assigned to the slot.
    """

    sub_category = models.ForeignKey(
        JobSubcategory, on_delete=models.CASCADE, related_name="slots"
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    date = models.DateField()
    employees = models.ManyToManyField(Employee, related_name="slots", blank=True)

    def __str__(self):
        return f"{self.sub_category} - {self.date} {self.start_time} - {self.end_time}"

    class Meta:
        verbose_name = "Slot"
        verbose_name_plural = "Slots"

    def clean(self):
        if self.start_time and self.end_time:
            # Combine the times with a reference date
            start_datetime = datetime.combine(date.today(), self.start_time)
            end_datetime = datetime.combine(date.today(), self.end_time)

            # Calculate the duration in minutes
            duration = (end_datetime - start_datetime).total_seconds() / 60

            if duration <= 0:
                raise ValidationError("End time must be after start time.")
            if duration % 15 != 0:
                raise ValidationError("Slot duration must be a multiple of 15 minutes.")
            return super().clean()
