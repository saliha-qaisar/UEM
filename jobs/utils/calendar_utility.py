import calendar
import logging
import os
from datetime import datetime, timedelta

from celery import shared_task
from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.utils.timezone import now
from dotenv import load_dotenv

from jobs.models import Calendar

load_dotenv(override=True)

logger = logging.getLogger(__name__)
no_of_months = int(os.environ.get("NO_OF_MONTHS", 2))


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


def create_calendar_for_employee(
    employee, start_month, start_year=None, no_of_months=2
):
    """
    Create calendar entries for an employee starting from (start_year, start_month)
    for `no_of_months` months. Safe for high concurrency scenarios.
    """

    if start_year is None:
        start_year = now().year

    start_date = datetime(start_year, start_month, 1)

    calendar_entries = []

    months_to_create = [
        (start_date + relativedelta(months=i)) for i in range(no_of_months)
    ]
    year_months = [(dt.year, dt.month) for dt in months_to_create]

    existing_cal_within_range = Calendar.objects.filter(
        employee=employee,
        year__in=[y for y, _ in year_months],
        month__in=[m for _, m in year_months],
    ).values_list("year", "month", "week")
    valid_months = set(year_months)
    existing = {
        (y, m, w) for (y, m, w) in existing_cal_within_range if (y, m) in valid_months
    }

    for year, month in year_months:
        weeks = get_num_weeks_sunday_start(year, month)
        for week in range(1, weeks + 1):
            if (year, month, week) not in existing:
                calendar_entries.append(
                    Calendar(
                        employee=employee,
                        year=year,
                        month=month,
                        week=week,
                    )
                )

    # Bulk create entries
    if calendar_entries:
        try:
            with transaction.atomic():
                Calendar.objects.bulk_create(calendar_entries, batch_size=500)
        except Exception as e:
            print(f"Error creating calendar for {employee}: {e}")


@shared_task(queue="default", routing_key="task.append_employee")
def ensure_next_months_calendar(batch_size=1000):
    """
    Periodic task to ensure calendar exists for all active employees for the next N months.
    Optimized for 15,000+ employees using batching and bulk inserts.
    """

    today = now().date()

    # Generate list of (year, month) pairs for next N months
    year_month_pairs = [
        (dt.year, dt.month)
        for dt in [
            today.replace(day=1) + relativedelta(months=i)
            for i in range(1, no_of_months + 1)
        ]
    ]
    print("Months to create", year_month_pairs)

    offset = 0
    created_count = 0
    from users.models import Employee

    while True:
        employees = list(
            Employee.objects.filter(is_active=True)
            .only("id")
            .order_by("id")[offset : offset + batch_size]
        )

        if not employees:
            break

        employee_ids = [e.id for e in employees]

        existing_entries = set(
            Calendar.objects.filter(
                employee_id__in=employee_ids,
                year__in=[y for y, _ in year_month_pairs],
                month__in=[m for _, m in year_month_pairs],
            ).values_list("employee_id", "year", "month", "week")
        )

        new_calendars = []

        for employee in employees:
            for year, month in year_month_pairs:
                weeks = get_num_weeks_sunday_start(year, month)
                for week in range(1, weeks + 1):
                    key = (employee.id, year, month, week)
                    if key not in existing_entries:
                        new_calendars.append(
                            Calendar(
                                employee_id=employee.id,
                                year=year,
                                month=month,
                                week=week,
                            )
                        )

        if new_calendars:
            with transaction.atomic():
                Calendar.objects.bulk_create(new_calendars, batch_size=1000)
            created_count += len(new_calendars)

        offset += batch_size

    print(f"{created_count} calendar entries created for next {no_of_months} months.")

    return f"{created_count} calendar entries created for next {no_of_months} months."


def get_calendar_ids_between_dates(start_date, end_date):
    calendar_ids = []
    if isinstance(start_date, str):
        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
    if isinstance(end_date, str):
        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

    current_date = start_date

    from .shift_utility import map_date_to_week

    while current_date <= end_date:

        year = current_date.year
        month = current_date.month
        week = map_date_to_week(year, month, current_date.day)

        calendar_week = Calendar.objects.filter(
            year=year, month=month, week=week
        ).first()

        if calendar_week and calendar_week.id not in calendar_ids:
            calendar_ids.append(calendar_week.id)

        current_date += timedelta(days=1)
    print("Calendar Ids", calendar_ids)

    return calendar_ids


logger = logging.getLogger(__name__)


@shared_task(bind=True, queue="nightly", routing_key="nightly.cleanup_old_calendars")
def cleanup_old_calendars(self):
    """
    Scheduled task to delete last month's calendars for all employees.
    Runs on the 1st of each month.
    """
    try:
        today = now().date()
        last_month = today - timedelta(days=today.day)

        # Delete in optimized batches
        deleted_count = 0
        batch_size = 1000

        qs = Calendar.objects.filter(
            year=last_month.year,
            month=last_month.month,
        )
        total_count = qs.count()

        logger.info(f"Starting deletion of {total_count} calendars")

        batch_size = 1000
        deleted_count = 0

        while True:

            batch_ids = qs.values_list("id", flat=True)[:batch_size]
            if not batch_ids:
                break

            with transaction.atomic():
                delete_count = Calendar.objects.filter(id__in=batch_ids).delete()[0]
                deleted_count += delete_count
                logger.info(
                    f"Deleted {delete_count} calendars (total: {deleted_count}/{total_count})"
                )

        logger.info(f"Completed calendar cleanup. Total deleted: {deleted_count}")
        return deleted_count

    except Exception as e:
        logger.error(f"Calendar cleanup failed: {str(e)}")
        raise self.retry(exc=e, countdown=60 * 5)  # Retry after 5 minutes
