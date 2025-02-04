import calendar
from datetime import datetime

from django.forms import ValidationError
from jobs.models import Shift, Calendar
from django.core.exceptions import ObjectDoesNotExist

from jobs.constants import day_mapping


def map_date_to_week(year, month, day):
    """
    Maps a given date (year, month, day) to its corresponding week number
    based on custom logic for week calculation.
    """
    first_weekday, days_in_month = calendar.monthrange(year, month)
    total_days = day + first_weekday

    week = (total_days // 7) + 1

    # Ensuring the week is valid
    weeks_in_month = (days_in_month + first_weekday) // 7
    if (days_in_month + first_weekday) % 7 != 0:
        weeks_in_month += 1

    if not (1 <= week <= weeks_in_month):
        raise ValueError(
            f"Invalid week calculation for {year}-{month:02d}-{day:02d}. "
            f"Calculated week: {week}, but the month has {weeks_in_month} weeks."
        )

    return week


def get_shift_for_employee_on_date(
    given_date=None, employee=None, month=None, year=None
):
    """
    Given an employee and a date, retrieve the shifts for the specified date.

    Args:
        employee: Employee object to retrieve the calendar.
        given_date (datetime or str): The date for which shifts are to be fetched.
        month (int): The month for which shifts are to be fetched.
        year (int): The year for which shifts are to be fetched.

    Returns:
        List of shifts
    """
    filters = {}
    if given_date is not None:
        if isinstance(given_date, str):
            given_date = datetime.strptime(given_date, "%Y-%m-%d")

        year = given_date.year
        month = given_date.month
        day = given_date.day
        week = map_date_to_week(year, month, day)
        filters.update({"year": year, "month": month, "week": week})
    if month:
        filters["month"] = month
    if year:
        filters["year"] = year
    if employee:
        filters["employee"] = employee

    try:

        calendars = Calendar.objects.filter(**filters)

        if not calendars:
            raise ObjectDoesNotExist

    except ObjectDoesNotExist:
        if given_date:
            error_message = (
                f"Calendar for {filters.get('year')}, {filters.get('month')}, "
                f"Week {filters.get('week')} does not exist."
            )
        else:
            error_message = f"Calendar for {filters.get('employee')} does not exist."
        raise ValidationError(error_message)

    try:
        shifts_by_day = {}
        for calendar in calendars:
            employee_name = calendar.employee.first_name
            shift = Shift.objects.get(calendar=calendar)

            month = calendar.month
            week = calendar.week
            week_str = f"week {week} of month {month}"

            if employee_name not in shifts_by_day:
                shifts_by_day[employee_name] = {}

            if week_str not in shifts_by_day[employee_name]:
                shifts_by_day[employee_name][week_str] = {}

            if given_date:
                # Data for specific Date

                day_of_week = given_date.weekday()
                day_field = day_mapping[day_of_week]

                shift_data = getattr(shift, day_field, None)
                if shift_data:
                    shifts_by_day[employee_name][week_str][day_field] = shift_data
            else:
                # if date is not mentioned than data for all Calendar objects based on year or month and in case of absence of these params all the records present in DB.

                for day_field in day_mapping.values():
                    shift_data = getattr(shift, day_field, None)
                    if shift_data:
                        shifts_by_day[employee_name][week_str][day_field] = shift_data

    except ObjectDoesNotExist:
        raise ValidationError(f"No shift found for this {employee} in calendar.")

    return shifts_by_day
