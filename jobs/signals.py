import json
import os

from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django_celery_beat.models import CrontabSchedule, PeriodicTask
from dotenv import load_dotenv

load_dotenv(override=True)


@receiver(post_migrate)
def setup_periodic_tasks(sender, **kwargs):
    if os.environ.get("ENVIRONMENT") != "development":
        if sender.name == "jobs":
            yearly_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="10", hour="19", day_of_month="28", month_of_year="12"
            )
            PeriodicTask.objects.get_or_create(
                crontab=yearly_schedule,
                name="Create Employee Calendars Yearly",
                task="jobs.utils.calendar_utility.create_employee_calendars",
                defaults={"kwargs": json.dumps({})},
            )

            monthly_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="21", day_of_month="28"
            )

            PeriodicTask.objects.get_or_create(
                crontab=monthly_schedule,
                name="Create Employee Monthly Shifts",
                task="jobs.utils.shift_utility.create_employee_shifts",
                defaults={"kwargs": json.dumps({})},
            )

            daily_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="23"
            )
            PeriodicTask.objects.update_or_create(
                name="Create Employee Slots",
                defaults={
                    "crontab": daily_schedule,
                    "task": "jobs.utils.slot_utility.create_slots_for_one_day",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )
            daily_schedule_deletion, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="1"
            )
            PeriodicTask.objects.update_or_create(
                name="Delete Employee Previous Slots",
                defaults={
                    "crontab": daily_schedule_deletion,
                    "task": "jobs.utils.slot_utility.delete_previous_slots",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )
