from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.forms import ValidationError
from users.models.timestamp import Timestamp
import calendar
from jobs.constants import day_mapping, month_mapping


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
        default=1, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta:
        unique_together = ("employee", "year", "month", "week")

    def clean(self):
        """
        Custom validation to ensure the selected week is valid based on the year and month.
        """
        first_weekday, days_in_month = calendar.monthrange(self.year, self.month)

        weeks_in_month = (days_in_month + first_weekday) // 7
        if (days_in_month + first_weekday) % 7 != 0:
            weeks_in_month += 1

        if not (1 <= self.week <= weeks_in_month):
            raise ValidationError(
                {
                    "week": f"Invalid week {self.week} for {calendar.month_name[self.month]} {self.year}. "
                    f"The month has {weeks_in_month} weeks."
                }
            )

    def __str__(self):
        """
        String representation of the JobCategory object.
        """

        return f"Week Number  {self.week} of month {month_mapping[self.month]} {self.year} for {self.employee}"
