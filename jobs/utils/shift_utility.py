import calendar
import logging
import os
from datetime import date, datetime, timedelta

from celery import group, shared_task
from dateutil.relativedelta import relativedelta
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Max
from django.forms import ValidationError
from django.utils.timezone import now
from dotenv import load_dotenv

from jobs.constants import day_mapping
from jobs.models import Calendar, Shift
from jobs.utils.calendar_utility import get_num_weeks_sunday_start

logger = logging.getLogger(__name__)

load_dotenv(override=True)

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
        print("effective_date", effective_date)
        print("last_date", last_date)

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


@shared_task(bind=True, queue="nightly", routing_key="nightly.create_next_month_shifts")
def create_next_month_shifts(self):
    """
    Main task triggered on 28th of each month to coordinate shift and calendar creation
    """
    today = now().date()
    current_year = today.year
    current_month = today.month
    batch_size = 200

    if current_month == 12:
        next_month = 1
        next_year = current_year + 1
    else:
        next_month = current_month + 1
        next_year = current_year

    from users.models import Employee

    all_employees = list(
        Employee.objects.filter(is_active=True, shifts__isnull=False).values(
            "id", "shifts"
        )
    )

    batches = [
        all_employees[i : i + batch_size]
        for i in range(0, len(all_employees), batch_size)
    ]

    task_group = group(
        process_employee_batch.s(batch, next_year, next_month) for batch in batches
    )
    return task_group.apply_async(queue="default")


@shared_task(bind=True, queue="nightly", routing_key="nightly.process_employee_batch")
def process_employee_batch(self, employees_batch, year, month):
    """Process a batch of employees"""
    try:
        from users.models import Employee

        success_count = 0
        print("employees_batch", now().date())

        for emp_data in employees_batch:
            try:
                employee = Employee.objects.get(id=emp_data["id"])
                shifts_con = convert_shifts_to_24_hour_format(emp_data["shifts"])

                add_shifts_for_effective_date(
                    employee=employee,
                    effective_date=now().date(),
                    shifts_dict=shifts_con,
                )
                success_count += 1
            except Exception as e:
                logger.error(
                    f"Failed processing employee {emp_data.get('id')}: {str(e)}"
                )
                continue

        return {
            "total": len(employees_batch),
            "success": success_count,
            "failed": len(employees_batch) - success_count,
        }
    except Exception as e:
        logger.error(f"Batch processing failed: {str(e)}")
        raise self.retry(exc=e, countdown=60)
