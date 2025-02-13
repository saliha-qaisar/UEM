from django_celery_beat.models import PeriodicTask, CrontabSchedule, IntervalSchedule
import json
from django.db.models.signals import post_migrate
from django.dispatch import receiver


@receiver(post_migrate)
def setup_periodic_tasks(sender, **kwargs):
    if sender.name == "jobs":
        schedule, _ = CrontabSchedule.objects.get_or_create(
            minute="10", hour="19", day_of_month="31", month_of_year="12"
        )
        PeriodicTask.objects.get_or_create(
            crontab=schedule,
            name="Create Employee Calendars Yearly",
            task="jobs.utils.calendar_utility.create_employee_calendars",
            defaults={"kwargs": json.dumps({})},
        )
