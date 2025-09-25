import calendar
from datetime import date, datetime, timedelta
import os
from dateutil.relativedelta import relativedelta

from django.forms import ValidationError
from jobs.models import Shift, Calendar
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Max

from jobs.constants import day_mapping, MAX_SHIFTS_MONTH
from jobs.utils.calendar_utility import get_num_weeks_sunday_start
from celery import shared_task

from users.enums.user_status import UserStatus

max_shift_month = int(os.getenv("MAX_SHIFTS_MONTH", 1))


def check_overlap_shifts(shifts):
    """
    Validate the schedule by checking for overlapping shifts on the same day.

    Args:
    shifts (dict): A dictionary containing the schedule with days as keys and lists of shifts as values.

    Returns:
    bool: True if the shifts are valid, Otherwise raises a ValidationError.
    """
    for day, shift_list in shifts.items():
        converted_shifts = []

        for shift in shift_list:
            start, end = shift.split(" - ")
            start_time = datetime.strptime(start, "%I:%M%p")
            end_time = datetime.strptime(end, "%I:%M%p")

            if end_time < start_time:
                end_time = end_time.replace(day=start_time.day + 1)

            converted_shifts.append((start_time, end_time))

        for i in range(len(converted_shifts)):
            for j in range(i + 1, len(converted_shifts)):
                start1, end1 = converted_shifts[i]
                start2, end2 = converted_shifts[j]

                if (start1 < end2) and (start2 < end1):
                    raise ValidationError(f"Shifts overlap on {day}")

    return True


def convert_shifts_to_24_hour_format(shifts_dict):
    """
    Convert a dictionary of shifts from 12-hour format (AM/PM) to 24-hour format.

    Args:
    shifts_dict (dict): A dictionary where the keys are days of the week and the values are lists of shift strings
                        in 12-hour format (e.g., "09:00AM - 1:00PM").

    Returns:
    dict: A dictionary where the keys are days of the week and the values are lists of shift strings
          in 24-hour format.
    """

    def to_24_hour_format(time_str):

        if "AM" in time_str:
            time_str = time_str.replace("AM", "").strip()
            if time_str.startswith("12"):
                return time_str.replace("12", "00")
            else:
                return time_str
        else:
            time_str = time_str.replace("PM", "").strip()
            if time_str.startswith("12"):
                return time_str
            else:
                hour, minute = time_str.split(":")
                hour = str(int(hour) + 12)
                return f"{hour}:{minute}"

    converted_shifts = {}
    try:

        for day, shifts in shifts_dict.items():
            converted_shifts[day] = [
                f"{to_24_hour_format(start)} - {to_24_hour_format(end)}"
                for start, end in (shift.split(" - ") for shift in shifts)
            ]
        return converted_shifts

    except Exception as e:
        raise ValidationError(f"Error converting shifts: {str(e)}")


def convert_shifts_to_12_hour_format(shifts_dict):
    """
    Convert a dictionary of shifts from 24-hour format to 12-hour format (AM/PM).

    Args:
    shifts_dict (dict): A dictionary where the keys are days of the week and the values are lists of shift strings
                        in 24-hour format (e.g., "09:00 - 13:00").

    Returns:
    dict: A dictionary where the keys are days of the week and the values are lists of shift strings
          in 12-hour format.
    """

    def to_12_hour_format(time_str):
        hour, minute = map(int, time_str.split(":"))
        suffix = "AM"
        if hour == 0:
            hour = 12
        elif hour >= 12:
            suffix = "PM"
            if hour > 12:
                hour -= 12
        return f"{hour}:{minute:02}{suffix}"

    converted_shifts = {}

    # Convert each day's shifts
    for day, shifts in shifts_dict.items():
        converted_shifts[day] = [
            f"{to_12_hour_format(start)} - {to_12_hour_format(end)}"
            for start, end in (shift.split(" - ") for shift in shifts)
        ]

    return converted_shifts


def map_date_to_week(year, month, day):
    """
    Maps a given date (year, month, day) to its corresponding week number
    based on custom logic for week calculation.
    """
    first_weekday, days_in_month = calendar.monthrange(year, month)
    total_days = day + first_weekday

    week = (total_days // 7) + 1

    weeks_in_month = get_num_weeks_sunday_start(year, month)

    if not (1 <= week <= weeks_in_month):
        raise ValueError(
            f"Invalid week calculation for {year}-{month:02d}-{day:02d}. "
            f"Calculated week: {week}, but the month has {weeks_in_month} weeks."
        )

    return week


def calculate_week_of_date(date):
    # Ensure the input date is a datetime object
    if isinstance(date, str):
        date = datetime.strptime(date, "%Y-%m-%d")

    year = date.year
    month = date.month
    day = date.day

    # Get the first day of the month and its weekday
    first_day_of_month = calendar.monthrange(year, month)[0]  # 0=Monday, 6=Sunday
    num_days_in_month = calendar.monthrange(year, month)[1]

    # Determine adjusted first weekday for Sunday start
    adjusted_first_weekday = (
        first_day_of_month + 1
    ) % 7  # Convert Monday=0 to Sunday=0

    # Calculate the week number
    # The formula here takes into account the days up to the given date plus days from the previous week
    week_num = (
        day + adjusted_first_weekday + 6
    ) // 7  # +6 ensures we round up correctly

    return week_num


def get_shift_for_employee_on_date(
    given_date=None, employee=None, month=None, year=None, only_shift=False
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
        week = calculate_week_of_date(given_date)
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
                day_of_week = given_date.weekday()
                day_field = day_mapping[day_of_week]

                shift_data = getattr(shift, day_field, None)
                if shift_data:
                    shifts_by_day[employee_name][week_str][day_field] = shift_data
            else:

                for day_field in day_mapping.values():
                    shift_data = getattr(shift, day_field, None)
                    if shift_data:
                        shifts_by_day[employee_name][week_str][day_field] = shift_data

            if only_shift:
                return shift_data

    except ObjectDoesNotExist:
        raise ValidationError(f"No shift found for this {employee} in calendar.")

    return shifts_by_day


def get_end_date(effective_date, max_month):
    """Calculate the end date based on the effective date and the maximum number of months."""
    year = effective_date.year
    month = effective_date.month

    month += max_month

    if month > 12:
        month = 1
        year += 1

    # If the original effective date is in November or December, the end date should be December 31

    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, last_day)


def daterange(start_date, end_date):
    """Generate a range of dates from start_date to end_date."""
    for n in range(int((end_date - start_date).days) + 1):
        yield start_date + timedelta(n)


def add_shifts_for_effective_date(employee, effective_date, shifts_dict):
    """
    Add shifts to the Shift model based on the effective date for the relevant weeks within the same year.

    Args:
        employee: The employee object.
        effective_date (datetime.date): The date from which shifts are based.
        shifts_dict (dict): A dictionary containing shifts for each day of the week.

    """
    try:

        effective_date = effective_date
        last_date = get_end_date(effective_date, max_shift_month)

        for given_date in daterange(effective_date, last_date):

            shift_data = shifts_dict[day_mapping[given_date.weekday()]]

            week = calculate_week_of_date(given_date)

            calendar, _ = Calendar.objects.get_or_create(
                employee=employee,
                year=given_date.year,
                month=given_date.month,
                week=week,
            )
            shift, created = Shift.objects.update_or_create(
                calendar=calendar,
                defaults={day_mapping[given_date.weekday()]: shift_data},
            )
    except Exception as e:
        raise ValidationError(f"Error Adding shifts: {str(e)}")


def update_shifts_for_effective_date(employee, effective_date, shifts_dict):
    """
    Add shifts to the Shift model based on the effective date for the relevant weeks within the same year.

    Args:
        employee: The employee object.
        effective_date (datetime.date): The date from which shifts are based.
        shifts_dict (dict): A dictionary containing shifts for each day of the week.

    """
    try:
        effective_date = effective_date.date()
        last_date = get_end_date(effective_date, max_shift_month)

        for given_date in daterange(effective_date, last_date):

            shift_data = shifts_dict[day_mapping[given_date.weekday()]]

            week = map_date_to_week(given_date.year, given_date.month, given_date.day)

            calendar, _ = Calendar.objects.get_or_create(
                employee=employee,
                year=given_date.year,
                month=given_date.month,
                week=week,
            )
            shift, created = Shift.objects.update_or_create(
                calendar=calendar,
                defaults={day_mapping[given_date.weekday()]: shift_data},
            )
    except Exception as e:
        raise ValidationError(f"Error updating shifts: {str(e)}")


@shared_task
def create_employee_shifts():
    """
    Fetch all employees and create their shifts.
    """
    from users.models import Employee

    shift_calendar_ids = Shift.objects.values_list("calendar_id", flat=True).distinct()

    if not shift_calendar_ids:
        return "No shifts found in the database."

    highest_calendar_ids = (
        Calendar.objects.filter(id__in=shift_calendar_ids)
        .values("employee")
        .annotate(max_calendar_id=Max("id"))
    )

    if not highest_calendar_ids:
        return "No matching calendar records found."

    result = Calendar.objects.filter(
        id__in=[item["max_calendar_id"] for item in highest_calendar_ids]
    ).values("employee", "id", "year", "month")

    if not result:
        return "No valid calendar records found for employees."

    current_year = datetime.now().year
    current_month = datetime.now().month
    current_date = datetime.now().date()
    next_month_first_day = current_date.replace(day=1) + relativedelta(months=1)

    for record in result:
        if record["year"] <= current_year and record["month"] <= current_month:
            try:
                employee = Employee.objects.get(id=record["employee"])

                if not employee.is_active:
                    continue

                if not hasattr(employee, "shifts") or not employee.shifts:
                    continue

                shifts_con = convert_shifts_to_24_hour_format(
                    shifts_dict=employee.shifts
                )
                add_shifts_for_effective_date(
                    employee, next_month_first_day, shifts_con
                )
            except Employee.DoesNotExist:
                continue

    return f"Employee shifts added successfully!"


@shared_task
def create_employee_shifts_manually():
    """
    Fetch all employees and create their shifts.
    """
    from users.models import Employee

    emp = Employee.objects.filter(status=UserStatus.ACTIVE.value)

    shift_calendar_ids = Shift.objects.values_list("calendar_id", flat=True).distinct()

    current_year = datetime.now().year
    current_month = datetime.now().month
    current_date = datetime.now().date()
    next_month_first_day = current_date.replace(day=1) + relativedelta(months=1)

    for emp in employee:
        if record["year"] <= current_year and record["month"] <= current_month:
            try:
                employee = Employee.objects.get(id=record["employee"])

                if not employee.is_active:
                    continue

                if not hasattr(employee, "shifts") or not employee.shifts:
                    continue

                shifts_con = convert_shifts_to_24_hour_format(
                    shifts_dict=employee.shifts
                )
                add_shifts_for_effective_date(
                    employee, next_month_first_day, shifts_con
                )
            except Employee.DoesNotExist:
                continue

    return f"Employee shifts added successfully!"
