from datetime import timedelta, date
from dateutil.relativedelta import relativedelta

from celery import shared_task
from django.db import transaction

from jobs.enums import FrequencyPattern, JobStatus
from jobs.models import Subscription, Job


def generate_visit_schedule(subscription):
    frequency_type = subscription.package.frequency_type
    execution_date = subscription.execution_date
    next_visit_date = subscription.second_execution_date
    validity = subscription.package.validity

    visits = []

    if frequency_type == FrequencyPattern.ONE_TIME.value:
        visits.append(
            {
                "date": execution_date.isoformat(),
                "status": "PENDING",
            }
        )

    elif frequency_type == FrequencyPattern.WEEKLY.value:
        for week in range(validity):
            exec_date = execution_date + timedelta(weeks=week)
            visits.append(
                {
                    "date": exec_date.isoformat(),
                    "status": "PENDING",
                }
            )

    elif frequency_type == FrequencyPattern.BI_WEEKLY.value:

        for week in range(0, validity, 2):
            exec_date = execution_date + timedelta(weeks=week)
            visits.append(
                {
                    "date": exec_date.isoformat(),
                    "status": "PENDING",
                }
            )

    elif frequency_type == FrequencyPattern.TWICE_WEEK.value:
        gap = (next_visit_date - execution_date).days
        for week in range(validity):
            base_date = execution_date + timedelta(weeks=week)
            visits.append(
                {
                    "date": base_date.isoformat(),
                    "status": "PENDING",
                }
            )

            base_date += timedelta(days=gap)
            visits.append(
                {
                    "date": base_date.isoformat(),
                    "status": "PENDING",
                }
            )

    elif frequency_type == FrequencyPattern.MONTHLY.value:

        for month in range(validity):
            exec_date = execution_date + relativedelta(months=month)
            visits.append(
                {
                    "date": exec_date.isoformat(),
                    "status": "PENDING",
                }
            )

    return visits
