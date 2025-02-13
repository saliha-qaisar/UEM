import calendar
from datetime import date, datetime, timedelta, time
from django.utils.timezone import now
from jobs.models import Calendar
from celery import shared_task


def get_num_weeks_sunday_start(year, month):
    # Get the number of days in the month and the first weekday of the month
    num_days = calendar.monthrange(year, month)[1]
    first_weekday = calendar.monthrange(year, month)[0]  # 0=Monday, 6=Sunday

    # Adjust first weekday for Sunday start
    # Convert weekday (0 = Monday ... 6 = Sunday) to (0 = Sunday ... 6 = Saturday)
    if first_weekday == 6:
        # If the first day is Sunday
        adjusted_first_weekday = 0
    else:
        adjusted_first_weekday = (
            first_weekday + 1
        )  # Shift by +1 to make it Sunday-first

    # Calculate the total number of weeks, adjusting for partial weeks
    weeks = (
        num_days + adjusted_first_weekday + 6
    ) // 7  # +6 ensures we round up correctly

    return weeks


def create_calendar_for_employee(employee, month):
    """Create calendar for employee. Accepts employee and month as parameters."""

    current_year = now().year
    for month in range(month, 13):
        weeks_in_month = get_num_weeks_sunday_start(current_year, month)
        for week in range(1, weeks_in_month + 1):
            Calendar.objects.get_or_create(
                employee=employee,
                year=current_year,
                month=month,
                week=week,
            )


@shared_task
def create_employee_calendars():
    """
    Fetch all employees and create their calendar for the upcoming year.
    """
    year = datetime.now().year + 1
    from users.models import Employee

    employees = Employee.objects.all()

    for employee in employees:
        for month in range(1, 13):
            weeks_in_month = get_num_weeks_sunday_start(year, month)
            for week in range(1, weeks_in_month + 1):
                Calendar.objects.get_or_create(
                    employee=employee,
                    year=year,
                    month=month,
                    week=week,
                )

    return f"Employee calendars for {year} created successfully!"
