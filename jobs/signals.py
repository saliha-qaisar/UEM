from django.utils import timezone
import json
import os

from django.db.models.signals import post_migrate
from django.dispatch import receiver
from users.constants import PAYROLL_EXECUTION_DATE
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
                day_of_month="30",
                month_of_year="12",
                timezone=tz,
            )
            PeriodicTask.objects.update_or_create(
                name="Create yearly leaves quota",
                defaults={
                    "crontab": yearly_schedule,
                    "task": "jobs.utils.availed_leaves_utility.create_yearly_leaves_quota",
                    "kwargs": json.dumps({}),
                },
            )

            monthly_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0", hour="21", day_of_month="28", timezone=tz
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
                minute="15", hour="17", timezone=tz
            )
            PeriodicTask.objects.update_or_create(
                name="Auto Reschedule Overdue Jobs Task",
                defaults={
                    "crontab": daily_schedule,
                    "task": "jobs.tasks.worker_assignment_task.auto_reschedule_overdue_jobs_task",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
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
            five_minute_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="*/1", timezone=tz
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
            daily_morning_schedule, _ = CrontabSchedule.objects.update_or_create(
                minute="00", hour="09", timezone=tz
            )
            PeriodicTask.objects.update_or_create(
                name="Create next visits of subscriptiona",
                defaults={
                    "crontab": daily_morning_schedule,
                    "task": "jobs.utils.subscription_utility.auto_schedule_upcoming_visits",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )
            daily_subscription_nightly_schedule, _ = (
                CrontabSchedule.objects.update_or_create(
                    minute="50", hour="23", timezone=tz
                )
            )
            PeriodicTask.objects.update_or_create(
                name="Update next visits date of subscriptions and mark expired subscription",
                defaults={
                    "crontab": daily_subscription_nightly_schedule,
                    "task": "jobs.utils.subscription_utility.check_and_update_missed_visits",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )

        if sender.name == "users":
            tz = timezone.get_current_timezone()
            daily_schedule, _ = CrontabSchedule.objects.get_or_create(
                minute="0",
                hour="8",
                timezone=tz,
            )
            PeriodicTask.objects.update_or_create(
                name="Update Contract Installments Statuses",
                defaults={
                    "crontab": daily_schedule,
                    "task": "users.utils.contract_utility.update_contract_installment_statuses",
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )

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
