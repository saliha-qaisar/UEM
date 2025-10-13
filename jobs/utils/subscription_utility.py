from datetime import timedelta, date, datetime
from dateutil.relativedelta import relativedelta
import json
from celery import shared_task
from django.db import transaction
from django.db.models import Q

from jobs.enums import FrequencyPattern, JobStatus
from jobs.enums.job_occurrence import JobOccurrenceType
from jobs.enums.subscription_status import SubscriptionStatus
from jobs.models import Subscription, Job
from jobs.models.booking import Booking
from jobs.models.package import PackageService
from jobs.serializers.booking_serializer import BookingSerializer
from jobs.serializers.job_serializer import JobSerializer
from jobs.tasks.worker_assignment_task import worker_assignment_task
from jobs.utils.slot_utility import get_all_available_slots_with_spillage_against_date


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


def handle_subscription_after_invoice(invoice):
    subscription = invoice.subscription
    next_visit_date = subscription.next_visit_date

    today = date.today()
    tomorrow = today + timedelta(days=1)

    if next_visit_date in [today, tomorrow]:
        print(f"⚡Immediate scheduling triggered for visit on {next_visit_date}")
        schedule_visit_for_subscription(subscription, next_visit_date)


@shared_task(queue="nightly", routing_key="nightly.auto_schedule_upcoming_visits")
def auto_schedule_upcoming_visits():
    """
    Celery task: Run daily at 8:00 AM  to check if any subscription has
    a visit due in the next 2 days and schedule all jobs for it.
    """

    today = date.today()
    upcoming_date = today + timedelta(days=2)

    subscriptions = Subscription.objects.filter(
        status=SubscriptionStatus.ACTIVE.value,
        next_visit_schedule__lte=upcoming_date,
        next_visit_schedule__gte=today,
    )

    for sub in subscriptions:

        visit_schedule = sub.visit_dates or []
        next_visit = next(
            (
                v
                for v in visit_schedule
                if v["date"] == sub.next_visit_schedule.strftime("%Y-%m-%d")
            ),
            None,
        )

        if not next_visit or next_visit["status"] != "PENDING":
            continue

        try:
            with transaction.atomic():

                schedule_visit_for_subscription(sub, sub.next_visit_schedule)

                next_visit["status"] = "SCHEDULED"

                sub.visit_dates = visit_schedule
                sub.save(update_fields=["visit_dates"])
        except Exception as e:
            print(f" Failed to schedule subscription {sub.id}: {e}")


def schedule_visit_for_subscription(subscription, visit_date):
    preferred_time = subscription.preferred_start_time

    preferred_dt = datetime.combine(visit_date, preferred_time)

    package_services = PackageService.objects.filter(package=subscription.package)

    for service in package_services:

        available_slots = get_all_available_slots_with_spillage_against_date(
            date=str(visit_date),
            segregation_type=service.segregation,
            no_of_hours=service.duration_hours,
            no_of_employees=service.workers_count,
        )

        filtered_slots = [s for s in available_slots if s["start_time"] >= preferred_dt]
        slot = None

        if filtered_slots:
            manual = False
            slot = filtered_slots[0]
        else:
            manual = True

        create_job_from_slot(
            subscription=subscription,
            slot=slot,
            service=service,
            duration_hours=service.duration_hours,
            worker_count=service.workers_count,
            date=str(visit_date),
            manual=manual,
        )

        print(
            f"✅ {service.segregation.name} scheduled on {visit_date} at {slot['start_time']}"
        )
        return True


from jobs.models import Job


def create_job_from_slot(
    subscription,
    slot,
    service,
    duration_hours,
    worker_count,
    date,
    manual=False,
):
    """
    Create a Job entry from an available slot.
    """

    date = date
    start_time = subscription.preferred_start_time
    if slot:
        start_time = slot["start_time"]
        end_time = slot["end_time"]
        date = start_time.date()

    job = Job.objects.create(
        subscription=subscription,
        segregation_type=service.segregation,
        client=subscription.client,
        no_of_employees=worker_count,
        no_of_hours=duration_hours,
        address=subscription.address.address,
        latitude=subscription.address.latitude,
        longitude=subscription.address.longitude,
        price=0.0,
        detailed_address=subscription.detailed_address,
        schedule_medium=JobOccurrenceType.RECURRING.value,
    )

    booking_data = {
        "job": job,
        "scheduled_time": start_time.time(),
        "start_time": start_time.time(),
        "date": date,
        "estimated_completed_hours": duration_hours,
    }
    booking = Booking.objects.create(**booking_data)

    if manual:
        job.status = JobStatus.ESCALATED_TO_COORDINATOR.value

    if not manual:
        job.status = JobStatus.PENDING_SCHEDULING.value
        job.save()
        job_serialized_data = JobSerializer(job).data if job else None
        booking_serialized_data = BookingSerializer(booking).data if booking else None
        worker_assignment_task(job=job_serialized_data, booking=booking_serialized_data)

    print(
        f"✅ Job #{job.id} created for service {service.segregation.name} ({start_time} → {end_time})"
    )
    return job


@shared_task(queue="nightly", routing_key="nightly.expire_subscriptions")
def auto_expire_subscriptions():
    """
    Run nightly at 11:50 PM.
    Checks if today is the last day of any subscription
    and marks it as expired.
    """
    today = date.today()

    subscriptions = Subscription.objects.filter(
        status=SubscriptionStatus.ACTIVE.value, end_date=today
    )

    for sub in subscriptions:
        try:
            with transaction.atomic():
                sub.status = SubscriptionStatus.INACTIVE.value
                sub.save(update_fields=["status"])
                print(f"Subscription {sub.id} marked as EXPIRED.")
        except Exception as e:
            print(f" Failed to mark subscription {sub.id} as expired: {e}")


def mark_visit_complete_if_all_jobs_done(subscription, visit_date):
    from jobs.models import Job

    jobs = Job.objects.filter(subscription=subscription, booking__date=visit_date)

    if all(job.status == JobStatus.COMPLETED.value for job in jobs):

        visit_dates = subscription.visit_dates or []
        if isinstance(visit_dates, str):
            visit_dates = json.loads(visit_dates)
        for v in visit_dates:
            if v["date"] == visit_date.isoformat():
                v["status"] = "COMPLETED"
        subscription.visit_dates = visit_dates

        subscription.completed_visits += 1

        subscription.next_visit_schedule = None
    next_visit = next((v for v in visit_dates if v["status"] == "PENDING"), None)

    if next_visit:
        subscription.next_visit_schedule = datetime.strptime(
            next_visit["date"], "%Y-%m-%d"
        ).date()

    else:
        today = date.today()
        if subscription.ending_date and subscription.ending_date <= today + timedelta(
            days=1
        ):
            subscription.next_visit_schedule = None
            subscription.status = SubscriptionStatus.INACTIVE.value
            subscription.save(update_fields=["next_visit_schedule", "status"])
        else:

            subscription.next_visit_schedule = None

    subscription.save(
        update_fields=[
            "visit_dates",
            "status",
            "next_visit_schedule",
            "completed_visits",
        ]
    )
    print("Updated subscription", subscription.next_visit_schedule)


@shared_task(queue="nightly", routing_key="nightly.check_missed_visits")
def check_and_update_missed_visits():
    """
    Nightly task (run at 11:50 PM) to check if today's visit was missed,
    and move to the next pending visit in the schedule.
    """

    today = date.today()

    subscriptions = Subscription.objects.filter(
        status=SubscriptionStatus.ACTIVE.value
    ).filter(Q(next_visit_schedule__lte=today) | Q(next_visit_schedule__isnull=True))

    for subscription in subscriptions:

        visit_dates = subscription.visit_dates or []
        if isinstance(visit_dates, str):
            visit_dates = json.loads(visit_dates)

        next_visit = subscription.next_visit_schedule
        if not next_visit:
            pending_visit = next(
                (v for v in visit_dates if v["status"] == "PENDING"), None
            )

            if pending_visit:
                subscription.next_visit_schedule = datetime.strptime(
                    pending_visit["date"], "%Y-%m-%d"
                ).date()
            else:

                if (
                    subscription.ending_date
                    and subscription.ending_date <= today + timedelta(days=1)
                ):
                    subscription.status = SubscriptionStatus.INACTIVE.value
                subscription.next_visit_schedule = None

            subscription.save(update_fields=["next_visit_schedule", "status"])
            continue

        if next_visit and next_visit <= today:

            for visit in visit_dates:
                if (
                    visit["date"] == next_visit.isoformat()
                    and visit["status"] == "PENDING"
                ):
                    visit["status"] = "MISSED"

            upcoming_visit = next(
                (
                    v
                    for v in visit_dates
                    if v["status"] == "PENDING" and v["date"] > today.isoformat()
                ),
                None,
            )

            if upcoming_visit:
                subscription.next_visit_schedule = datetime.strptime(
                    upcoming_visit["date"], "%Y-%m-%d"
                ).date()
            else:
                if (
                    subscription.ending_date
                    and subscription.ending_date <= today + timedelta(days=1)
                ):
                    subscription.next_visit_schedule = None
                    subscription.status = SubscriptionStatus.INACTIVE.value
                    subscription.save(update_fields=["next_visit_schedule", "status"])
                else:

                    subscription.next_visit_schedule = None

            subscription.visit_dates = visit_dates
            subscription.save(
                update_fields=["visit_dates", "next_visit_schedule", "status"]
            )

            print(
                f"Updated subscription {subscription.id}: next visit -> {subscription.next_visit_schedule}"
            )
