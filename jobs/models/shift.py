import re
import calendar
from datetime import date
from datetime import time
from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from users.models import Timestamp
from .calendar import Calendar
from jobs.constants import day_mapping

ios_day_mapping = {
    0: "sunday_shifts",
    1: "monday_shifts",
    2: "tuesday_shifts",
    3: "wednesday_shifts",
    4: "thursday_shifts",
    5: "friday_shifts",
    6: "saturday_shifts",
}


class Shift(Timestamp):
    """
    Shift model to represent the one week schedule of employee

    """

    calendar = models.OneToOneField(
        Calendar, on_delete=models.CASCADE, max_length=250, related_name="Shift"
    )
    sunday = ArrayField(models.CharField(max_length=50), default=list, blank=True)

    monday = ArrayField(models.CharField(max_length=50), default=list, blank=True)
    tuesday = ArrayField(models.CharField(max_length=50), default=list, blank=True)
    wednesday = ArrayField(models.CharField(max_length=50), default=list, blank=True)
    thursday = ArrayField(models.CharField(max_length=50), default=list, blank=True)
    friday = ArrayField(models.CharField(max_length=50), default=list, blank=True)
    saturday = ArrayField(models.CharField(max_length=50), default=list, blank=True)

    def __str__(self):
        return f"Shifts of  {self.calendar.employee.first_name}.  "

    def clean(self):
        pass

    def clean_shift(self, shift_time):
        """
        Validates and normalizes a shift time to ensure it's in the format 'HH:mm - HH:mm'.
        Also checks that the start time is before the end time.
        """
        pattern = r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$"
        match = re.match(pattern, shift_time)

        if not match:
            raise ValidationError(
                f"Invalid shift time format: {shift_time}. Must be 'HH:mm - HH:mm'."
            )

        start_hour, start_minute, end_hour, end_minute = map(int, match.groups())

        start_time = time(start_hour, start_minute)
        end_time = time(end_hour, end_minute)

        if start_time >= end_time:
            raise ValidationError(
                f"Invalid shift time: Start time {start_time} must be before end time {end_time}."
            )

        return f"{start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}"

    def clean_day_shifts(self, shifts):
        """
        Validates and formats all shifts for a day.
        """
        return [self.clean_shift(shift) for shift in shifts]

    def validate_shifts_against_calendar(self):
        """
        Ensures that shifts are only set for valid days in the selected week based on the calendar.
        """
        year = self.calendar.year
        month = self.calendar.month
        week = self.calendar.week

        first_weekday, days_in_month = calendar.monthrange(year, month)

        # Create a list of dates for the month
        dates = [date(year, month, day) for day in range(1, days_in_month + 1)]

        # Create weeks starting with Sunday
        weeks = []
        current_week = []

        for day in dates:
            # If the current day is a Sunday and we already have a current_week, save it
            if day.weekday() == 6 and current_week:  # 6 corresponds to Sunday
                weeks.append(current_week)
                current_week = []
            current_week.append(day)

        # Append the remaining days as the last week
        if current_week:
            weeks.append(current_week)

        # Get valid dates for the requested week (adjusting for 0-indexing)
        valid_dates = weeks[week - 1] if 0 < week <= len(weeks) else []
        valid_days = [day.weekday() for day in valid_dates]

        # Validate each shift day
        for day_num, day_name in ios_day_mapping.items():
            shifts = getattr(self, day_name, [])
            if (
                day_num not in valid_days and shifts
            ):  # If the day isn't valid and has shifts
                raise ValidationError(
                    {
                        day_name: f"Shifts cannot be set for {day_name.title()} as it is outside the valid range for "
                        f"Week {week} in {calendar.month_name[month]} {year}."
                        f"Valid days for this week are: {', '.join(calendar.day_name[day] for day in valid_days)}."
                    }
                )

    # def validate_shifts_against_calendar(self):
    #     """
    #     Ensures that shifts are only set for valid days in the selected week based on the calendar.
    #     """
    #     year = self.calendar.year
    #     month = self.calendar.month
    #     week = self.calendar.week

    #     first_weekday, days_in_month = calendar.monthrange(year, month)
    #     dates = [date(year, month, day) for day in range(1, days_in_month + 1)]

    #     weeks = []
    #     current_week = []

    #     for day in dates:
    #         if day.weekday() == 0 and current_week:
    #             weeks.append(current_week)
    #             current_week = []
    #         current_week.append(day)

    #     if current_week:
    #         weeks.append(current_week)

    #     valid_dates = weeks[week - 1]
    #     valid_days = [day.weekday() for day in valid_dates]

    #     # Validate each shift day
    #     for day_num, day_name in day_mapping.items():
    #         shifts = getattr(self, day_name, [])
    #         if (
    #             day_num not in valid_days and shifts
    #         ):  # If the day isn't valid and has shifts
    #             raise ValidationError(
    #                 {
    #                     day_name: f"Shifts cannot be set for {day_name.title()} as it is outside the valid range for "
    #                     f"Week {week} in {calendar.month_name[month]} {year}."
    #                     f"Valid days for this week are: {', '.join(calendar.day_name[day] for day in valid_days)}."
    #                 }
    #             )

    def save(self, *args, **kwargs):
        """
        Override save to validate and format shift times.
        """
        days = [
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        ]
        for day in days:
            shifts = getattr(self, day, [])
            setattr(self, day, self.clean_day_shifts(shifts))
        self.validate_shifts_against_calendar()

        super().save(*args, **kwargs)
