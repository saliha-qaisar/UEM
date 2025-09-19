import calendar
import random
from datetime import date, datetime, timedelta, time
from django.core.management.base import BaseCommand
from django.forms import ValidationError
from jobs.enums import CategoryTypes
from jobs.models import (
    JobCategory,
    JobSubcategory,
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
from jobs.tasks.worker_assignment_task import get_combined_slots_with_buffer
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

    # def seed_job_categories(self):
    #     """
    #     Creates sample Categories, if they don't already exist.

    #     Currently hard-coded to create the categories:
    #     - Plumbing
    #     - Electrical
    #     - Cleaning
    #     - Carpentry
    #     """
    #     categories = ["Electrical", "Plumbing", "Cleaning", "Carpentry"]
    #     category_type, _ = CategoryType.objects.get_or_create(
    #         name=Category.JOB_CATEGORY.value
    #     )
    #     for name in categories:
    #         # Check if category already exists
    #         if not Category.objects.filter(
    #             name=name, category_type=category_type
    #         ).exists():
    #             category = Category(
    #                 name=name,
    #                 category_type=category_type,
    #                 no_of_employees=1,
    #                 is_active=True,
    #             )
    #             category.save()  # Save manually instead of using get_or_create()
    #             print(f"Created: {category}")

    # def seed_job_subcategories(self):
    #     categories = list(Category.objects.filter(category_type__name="job-category"))
    #     sub_category_type, _ = CategoryType.objects.get_or_create(
    #         name="job-sub-category"
    #     )
    #     price_per_unit = CategoryUnitPrice(
    #         title_of_unit="Number of Lights", unit=1, price=50.0
    #     )

    #     subcategories = [
    #         {"name": "Install Lights", "duration": 30},
    #         {"name": "Fix Leaks", "duration": 45},
    #         {"name": "Deep Cleaning", "duration": 60},
    #         {"name": "Furniture Assembly", "duration": 90},
    #     ]

    #     for i, subcat in enumerate(subcategories):
    #         parent_category = categories[i] if i < len(categories) else None

    #         try:
    #             with transaction.atomic():
    #                 # Create subcategory
    #                 subcategory = Category.objects.create(
    #                     name=subcat["name"],
    #                     category_type=sub_category_type,
    #                     parent_category=parent_category,
    #                     duration=subcat["duration"],
    #                     no_of_employees=1,
    #                     is_active=True,
    #                 )

    #                 # Add price_per_unit before validation kicks in
    #                 subcategory.price_per_unit.add(price_per_unit)

    #                 # Validate and save again
    #                 subcategory.full_clean()  # Ensure all validations pass
    #                 subcategory.save()  # Save the changes
    #         except ValidationError as e:
    #             print(f"⚠️ Validation Error for : {e}")

    # def seed_job(self):
    #     client = Client.objects.first()
    #     job_category = JobCategory.objects.first()
    #     job_subcategory = JobSubcategory.objects.filter(
    #         parent_categories=job_category
    #     ).first()

    #     if not client or not job_category or not job_subcategory:
    #         print(
    #             "Missing related data: Please ensure clients, job categories, and subcategories are seeded."
    #         )
    #         return

    #     employee = Employee.objects.first()
    #     jobs_data = [
    #         {
    #             "client": client,
    #             "job_subcategory": job_subcategory,
    #             "schedule_medium": "One Time",
    #             "status": "Pending Scheduling",
    #             "additional_notes": "This is a recurring job.",
    #             "rating": 4.5,
    #             "feedback": "Great service!",
    #             "location": "location 1",
    #         },
    #         {
    #             "client": client,
    #             "job_subcategory": job_subcategory,
    #             "schedule_medium": "One Time",
    #             "status": "Completed",
    #             "additional_notes": "This job was completed successfully.",
    #             "rating": 5.0,
    #             "feedback": "Excellent job!",
    #             "location": "location 2",
    #         },
    #     ]

    #     for data in jobs_data:
    #         job = Job.objects.create(**data)

    #         if employee:
    #             job.employees.add(employee)

    # def seed_calendars(self):
    #     employees = Employee.objects.all()
    #     current_year = now().year

    #     for employee in employees:
    #         for month in range(1, 13):
    #             first_weekday, days_in_month = calendar.monthrange(current_year, month)
    #             weeks_in_month = (days_in_month + first_weekday) // 7
    #             if (days_in_month + first_weekday) % 7 != 0:
    #                 weeks_in_month += 1
    #             for week in range(1, weeks_in_month + 1):
    #                 Calendar.objects.get_or_create(
    #                     employee=employee,
    #                     year=current_year,
    #                     month=month,
    #                     week=week,
    #                 )

    # def seed_shifts(self):
    #     calendars = Calendar.objects.all()

    #     for calendar in calendars:
    #         # Get valid days and dates for the calendar's week
    #         valid_days, _ = get_valid_days(calendar.year, calendar.month, calendar.week)

    #         # Map weekday integers to their names

    #         # Initialize shift data
    #         shifts_data = {
    #             day_mapping[day]: ["09:00 - 13:00", "14:00 - 19:00"]
    #             for day in valid_days
    #         }

    #         # Prepare data for the Shift model
    #         shift_fields = {
    #             "calendar": calendar,
    #         }

    #         for day_name in day_mapping.values():
    #             shift_fields[day_name] = shifts_data.get(
    #                 day_name, []
    #             )  # Empty for invalid days

    #         # Create or update the shift object
    #         shift, created = Shift.objects.get_or_create(
    #             calendar=calendar, defaults=shift_fields
    #         )

    #         if not created:
    #             # If the shift object already exists, update its fields
    #             for day_name, shifts in shift_fields.items():
    #                 setattr(shift, day_name, shifts)
    #             shift.save()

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

    def update_exisiting_coordinator(self):
        coord = Coordinator.objects.all()
        desg = Designation.objects.get_or_create(name="Super Admin")
        for c in coord:
            c.designation = desg[0]
            c.save()
