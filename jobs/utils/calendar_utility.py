import calendar
from datetime import datetime
from django.utils.timezone import now
from jobs.models import Calendar
from celery import shared_task


def get_num_weeks_sunday_start(year, month):
    """
    This Function calculates number of weeks for a given month of an year.
    Calculation is based on  this assumption that our week starts from sunday same as MAC default Calendar.

    """
    num_days = calendar.monthrange(year, month)[1]
    first_weekday = calendar.monthrange(year, month)[0]

    if first_weekday == 6:
        adjusted_first_weekday = 0
    else:
        adjusted_first_weekday = first_weekday + 1

    weeks = (num_days + adjusted_first_weekday + 6) // 7

    return weeks


def create_calendar_for_employee(employee, month):
    """Create calendar of an year for employee. Accepts employee and month as parameters."""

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
    Cron JOB
    Fetch all employees and create their calendar for the upcoming year.
    """
    year = datetime.now().year + 1
    from users.models import Employee

    employees = Employee.objects.all()

    for employee in employees:
        if not employee.is_active:
            continue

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
