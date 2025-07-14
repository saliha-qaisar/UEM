import calendar

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.forms import ValidationError
from django.utils.timezone import now

from jobs.constants import month_mapping
from users.models.timestamp import Timestamp


class Calendar(Timestamp):
    """
    Model to represent a workers calendar of one week.
    """

    employee = models.ForeignKey(
        "users.Employee",
        on_delete=models.CASCADE,
        related_name="employee_calendar",
    )
    year = models.PositiveSmallIntegerField(
        default=2025, validators=[MinValueValidator(2025)]
    )
    month = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    week = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(6)]
    )

    class Meta:
        unique_together = ("employee", "year", "month", "week")

    def clean(self):
        """
        Custom validation to ensure the selected week is valid based on the year and month.
        """

        from jobs.utils import get_num_weeks_sunday_start

        weeks_in_month = get_num_weeks_sunday_start(self.year, self.month)
        if not (1 <= self.week <= weeks_in_month):
            raise ValidationError(
                {
                    "week": f"Invalid week {self.week} for {calendar.month_name[self.month]} {self.year}. "
                    f"The month has {weeks_in_month} weeks."
                }
            )

    def save(self, *args, **kwargs):
        """
        Calls clean() before saving to enforce validation.
        """
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        """
        String representation of the Calendar object.
        """

        return f"Week Number  {self.week} of month {month_mapping[self.month]} {self.year} for {self.employee}"

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
