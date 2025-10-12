from django.utils import timezone
import json
import os
from users.constants import PAYROLL_EXECUTION_DATE
from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django_celery_beat.models import CrontabSchedule, PeriodicTask
from dotenv import load_dotenv

load_dotenv(override=True)


@receiver(post_migrate)
def setup_periodic_tasks(sender, **kwargs):
    if os.environ.get("ENVIRONMENT") != "development":
        if sender.name == "users":
            tz = timezone.get_current_timezone()
            monthly_payroll_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0",
                hour="2",
                day_of_month=PAYROLL_EXECUTION_DATE,
                timezone=tz,
            )

            PeriodicTask.objects.update_or_create(
                name="Calculate Monthly Payroll for All Workers",
                defaults={
                    "crontab": monthly_payroll_schedule,
                    "task": "users.utils.payroll_tasks.calculate_monthly_payroll_for_all",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )
