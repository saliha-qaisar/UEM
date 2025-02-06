import calendar
from datetime import date, datetime, timedelta, time
from django.utils.timezone import now
from jobs.models import Calendar


def create_calendar_for_employee(employee, month):
    """Create calendar for employee. Accepts employee and month as parameters."""

    current_year = now().year
    for month in range(month, 13):
        first_weekday, days_in_month = calendar.monthrange(current_year, month)
        weeks_in_month = (days_in_month + first_weekday) // 7
        if (days_in_month + first_weekday) % 7 != 0:
            weeks_in_month += 1
        for week in range(1, weeks_in_month + 1):
            Calendar.objects.get_or_create(
                employee=employee,
                year=current_year,
                month=month,
                week=week,
            )
