import json
import os
from django.utils import timezone
from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django_celery_beat.models import CrontabSchedule, PeriodicTask
from dotenv import load_dotenv

load_dotenv(override=True)


@receiver(post_migrate)
def setup_periodic_tasks(sender, **kwargs):
    if os.environ.get("ENVIRONMENT") != "development":
        if sender.name == "jobs":

            tz = timezone.get_current_timezone()
            yearly_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="10",
                hour="19",
                day_of_month="28",
                month_of_year="12",
                timezone="Asia/Riyadh",
            )
            PeriodicTask.objects.update_or_create(
                name="Create Employee Calendars Yearly",
                defaults={
                    "crontab": yearly_schedule,
                    "task": "jobs.utils.calendar_utility.create_employee_calendars",
                    "kwargs": json.dumps({}),
                },
            )

            monthly_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="21", day_of_month="28", timezone="Asia/Riyadh"
            )

            PeriodicTask.objects.update_or_create(
                name="Create Employee Monthly Shifts",
                defaults={
                    "crontab": monthly_schedule,
                    "task": "jobs.utils.shift_utility.create_employee_shifts",
                    "kwargs": json.dumps({}),
                },
            )

            daily_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="23", timezone="Asia/Riyadh"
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
                minute="0", hour="1", timezone="Asia/Riyadh"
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
            five_minute_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="*/1", timezone="Asia/Riyadh"
            )
            PeriodicTask.objects.update_or_create(
                name="Expire Invoices",
                defaults={
                    "crontab": five_minute_schedule,
                    "task": "jobs.utils.invoice_utility.expire_old_invoices",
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
