from datetime import date, datetime

from django.db import models
from django.forms import ValidationError

from users.models.timestamp import Timestamp


class Slot(Timestamp):
    """
    Model to represent time slots for a specific sub-category, including employees assigned to the slot.
    """

    segregation_type = models.ForeignKey(
        "SegregationType", on_delete=models.CASCADE, related_name="slots"
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    date = models.DateField()
    employees = models.ManyToManyField(
        "users.Employee", through="SlotEmployee", related_name="slots", blank=True
    )

    def __str__(self):
        return (
            f"{self.segregation_type} - {self.date} {self.start_time} - {self.end_time}"
        )

    class Meta:
        verbose_name = "Slot"
        verbose_name_plural = "Slots"
        ordering = ["segregation_type", "date", "start_time"]

    def clean(self):
        if self.start_time and self.end_time:
            start_datetime = datetime.combine(date.today(), self.start_time)
            end_datetime = datetime.combine(date.today(), self.end_time)

            duration = (end_datetime - start_datetime).total_seconds() / 60

            if duration <= 0:
                raise ValidationError("End time must be after start time.")
            if duration % 15 != 0:
                raise ValidationError("Slot duration must be a multiple of 15 minutes.")
            return super().clean()


class SlotEmployee(models.Model):
    """
    Model to associate employees with slots and include additional fields.
    """

    slot = models.ForeignKey(Slot, on_delete=models.CASCADE)
    employee = models.ForeignKey("users.Employee", on_delete=models.CASCADE)
    job_count = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.employee} in {self.slot} (Jobs: {self.job_count})"
