import calendar
import random
from datetime import date, datetime, timedelta, time
from django.core.management.base import BaseCommand
from django.forms import ValidationError
from jobs.enums import CategoryTypes
from jobs.models import (
    Calendar,
    Shift,
    Slot,
    Booking,
    Job,
    Category,
    CategoryType,
    AllowedParentType,
    CategoryUnitPrice,
)

from jobs.utils.availed_leaves_utility import create_yearly_leaves_quota
from jobs.utils.calendar_utility import create_calendar_for_employee
from jobs.utils.shift_utility import create_employee_shifts
from jobs.utils.slot_utility import (
    check_slots_availability,
    create_slots,
    create_slots_for_one_day,
    delete_previous_slots,
)
from users.enums.user_status import UserStatus
from users.models import Employee, Client
from django.utils.timezone import now
from jobs.constants import day_mapping, month_mapping
from users.models.coordinator import Coordinator
from users.models.designation import Designation


def get_valid_days(year, month, week):
    # Get the first weekday and number of days in the month
    first_weekday, days_in_month = calendar.monthrange(year, month)

    # Generate all dates for the month
    dates = [date(year, month, day) for day in range(1, days_in_month + 1)]

    # Group dates into weeks (starting on Monday)
    weeks = []
    current_week = []

    for day in dates:
        if day.weekday() == 0 and current_week:  # Monday starts a new week
            weeks.append(current_week)
            current_week = []
        current_week.append(day)

    if current_week:  # Append the last week
        weeks.append(current_week)

    # Get the valid dates for the specified week (1-based index)
    if week > len(weeks):
        raise ValueError(
            f"Week {week} is out of range for {calendar.month_name[month]} {year}."
        )

    valid_dates = weeks[week - 1]
    valid_days = [
        day.weekday() for day in valid_dates
    ]  # Weekdays as integers (0=Monday, 6=Sunday)

    return valid_days, valid_dates


class Command(BaseCommand):
    help = "Seed database with sample data for jobs-related models."

    def add_arguments(self, parser):
        parser.add_argument(
            "--seed",
            type=str,
            help="Specify which seed method to run (e.g. job, slot, category)",
        )
        parser.add_argument(
            "--date",
            type=str,
            help="Optional date input for seeders (format: YYYY-MM-DD)",
        )

    def handle(self, *args, **options):
        seed = options.get("seed")
        date_str = options.get("date")

        date_obj = None
        if date_str:
            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                self.stdout.write(
                    self.style.ERROR("Invalid date format. Use YYYY-MM-DD.")
                )
                return

        ### If manually wants to trigger seeding of a targeted date or the next valid date
        if seed == "one_day_slot":
            self.seed_slots_for_one_day(date_obj)

        elif seed == "slot":
            ### If manually wants to trigger seeding of slots for all segregation's
            self.seed_slots()
        elif seed == "delete_slot":
            ### If manually wants to trigger deletion of previous slots or a targeted date
            delete_previous_slots(date_obj)
        elif seed == "create_shifts":

            self.seed_shifts()
        elif seed == "create_calendars":

            self.seed_calendars()
        elif seed == "update_coordinators":
            self.update_exisiting_coordinator()
        elif seed == "create_sub_next_visits":
            self.seed_subscription_next_visit()
        elif seed == "create_payrolls_for_all":
            self.seed_payrolls_for_all()
        elif seed == "assign":
            self.seed_assign()
        self.seed_categories_types()

        self.stdout.write(self.style.SUCCESS("Successfully seeded database!"))

    def seed_categories_types(self):

        job_category, created = CategoryType.objects.get_or_create(
            name=CategoryTypes.JOB_CATEGORY.value
        )

        job_sub_category, created = CategoryType.objects.get_or_create(
            name=CategoryTypes.JOB_SUB_CATEGORY.value
        )

        if not AllowedParentType.objects.filter(
            parent_entity_type=job_category, child_entity_type=job_sub_category
        ).exists():
            AllowedParentType.objects.create(
                parent_entity_type=job_category, child_entity_type=job_sub_category
            )
            self.stdout.write(
                self.style.SUCCESS(f"Set job-category as parent of job-sub-category")
            )

    def seed_slots(self):
        create_slots()

    def seed_slots_for_one_day(self, date_obj=None):
        create_slots_for_one_day(date_obj)

    def delete_previous_slots(self, date_obj):
        delete_previous_slots(date_obj)

    def seed_shifts(self):
        create_employee_shifts()

    def seed_calendars(self):
        employee = Employee.objects.filter(status=UserStatus.ACTIVE.value)
        for emp in employee:
            create_calendar_for_employee(emp, datetime.now().month, datetime.now().year)

    def seed_subscription_next_visit(self):
        from jobs.utils.subscription_utility import check_and_update_missed_visits

        check_and_update_missed_visits()

    def seed_payrolls_for_all(self):
        from users.utils.payroll_tasks import calculate_monthly_payroll_for_all

        calculate_monthly_payroll_for_all()

    def update_exisiting_coordinator(self):
        coord = Coordinator.objects.all()
        desg = Designation.objects.get_or_create(name="Super Admin")
        for c in coord:
            c.designation = desg[0]
            c.save()

    def seed_assign(self):

        from jobs.tasks.worker_assignment_task import worker_assignment_task
        from jobs.models import Job, Booking
        from jobs.serializers import JobSerializer, BookingSerializer

        job = Job.objects.filter(id=77).first()
        booking = job.booking
        job_serializer = JobSerializer(job)
        booking_serializer = BookingSerializer(booking)

        worker_assignment_task(job=job_serializer.data, booking=booking_serializer.data)
