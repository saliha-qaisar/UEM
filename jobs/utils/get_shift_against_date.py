from datetime import datetime

from django.forms import ValidationError
from jobs.models import Shift, Calendar
from django.core.exceptions import ObjectDoesNotExist

day_mapping = {
    0: "monday",
    1: "tuesday",
    2: "wednesday",
    3: "thursday",
    4: "friday",
    5: "saturday",
    6: "sunday",
}


def get_shift_for_employee_on_date(employee, given_date):
    """
    Given an employee and a date, retrieve the shifts for the specified date.

    Args:
        employee: Employee object to retrieve the calendar.
        given_date (datetime or str): The date for which shifts are to be fetched.

    Returns:
        List of shifts for the specified date.
    """

    if isinstance(given_date, str):
        given_date = datetime.strptime(given_date, "%Y-%m-%d")

    year = given_date.year
    month = given_date.month
    week = given_date.isocalendar()[1]

    try:
        calendar = Calendar.objects.get(
            year=year, month=month, week=week, employee=employee
        )
    except ObjectDoesNotExist:
        raise ValidationError(
            f"Calendar for {year}, {month}, Week {week} does not exist."
        )

    try:
        shift = Shift.objects.get(calendar=calendar)
    except ObjectDoesNotExist:
        raise ValidationError(f"No shift found for this employee in calendar.")

    day_of_week = given_date.weekday()

    day_field = day_mapping[day_of_week]

    shifts = getattr(shift, day_field, [])
    return shifts
