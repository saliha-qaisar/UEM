import json
import os

from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django.utils import timezone
from django_celery_beat.models import CrontabSchedule, PeriodicTask
from dotenv import load_dotenv

load_dotenv(override=True)


@receiver(post_migrate)
def setup_periodic_tasks(sender, **kwargs):
    if os.environ.get("ENVIRONMENT") != "stag ":
        if sender.name == "jobs":
            tz = timezone.get_current_timezone()
            print(tz)

            monthly_schedule, _ = CrontabSchedule.objects.update_or_create(
                minute="0", hour="21", day_of_month="28", timezone=tz
            )

            PeriodicTask.objects.update_or_create(
                name="Create Employee Monthly Shifts and Calendar",
                defaults={
                    "crontab": monthly_schedule,
                    "task": "jobs.utils.shift_utility.create_next_month_shifts",
                    "kwargs": json.dumps({}),
                },
            )

            daily_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="23", timezone=tz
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
                minute="0", hour="1", timezone=tz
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
            monthly_schedule_deletion, _ = CrontabSchedule.objects.update_or_create(
                minute="15", hour="1", day_of_month="1", timezone=tz
            )
            PeriodicTask.objects.update_or_create(
                name="Delete Employee Previous calendars and Shifts",
                defaults={
                    "crontab": monthly_schedule_deletion,
                    "task": "jobs.utils.calendar_utility.cleanup_old_calendars",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )
