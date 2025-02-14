from django_celery_beat.models import PeriodicTask, CrontabSchedule
import json
from django.db.models.signals import post_migrate
from django.dispatch import receiver


@receiver(post_migrate)
def setup_periodic_tasks(sender, **kwargs):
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
