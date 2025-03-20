from datetime import datetime, timezone

from rest_framework.exceptions import ValidationError

from jobs.enums import JobStatus, JobType, JobResponse, EmployeeJobStatus
from jobs.constants import (
    CLIENT_VALID_STATUSES,
    EMPLOYEE_VALID_STATUSES,
)
from jobs.models import Job, JobEmployee
from users.utils import get_user_by_id
from users.enums import EmployeePaymentType
from django.db.models import Prefetch


def get_jobs_by_type(job_sub_category_type_id):
    """
    Helper function to retrieve jobs based on Seggregation type.
    """
    return (
        Job.objects.filter(Segregation_type__id=job_sub_category_type_id)
        .exclude(status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value])
        .distinct()
    )


def get_jobs_against_sub_category(job_sub_category_type_id):
    """
    Helper function to retrieve jobs based on Sub Category Type id.
    """
    return (
        Job.objects.filter(Segregation_type__category__id=job_sub_category_type_id)
        .exclude(status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value])
        .distinct()
    )


def get_jobs_against_category(job_category_type_id):
    """
    Helper function to retrieve jobs based on Category Type id.
    """
    return (
        Job.objects.filter(
            Segregation_type__category__parent_category__id=job_category_type_id
        )
        .exclude(status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value])
        .distinct()
    )


def convert_epoch_to_datetime(timestamp_ms):
    if not timestamp_ms or not timestamp_ms.isdigit() or len(timestamp_ms) != 13:
        raise Exception(
            "Invalid scheduled_time format. It should be a 13-digit integer representing milliseconds since epoch."
        )

    scheduled_time = datetime.fromtimestamp(int(timestamp_ms) / 1000.0, tz=timezone.utc)
    scheduled_time = scheduled_time.replace(tzinfo=None, microsecond=0)

    if scheduled_time.minute % 15 != 0:
        raise Exception(
            "scheduled_time must be aligned to a 15-minute interval (e.g., 14:45, 20:00, 1:30)."
        )

    return scheduled_time


def get_category_hierarchy(job):
    category = job.segregation_type.category if job.segregation_type else None
    category_hierarchy = []

    while category:
        category_hierarchy.append(category.name)
        category = category.parent_category

    return category_hierarchy


def get_client_jobs(client_id):
    client = get_user_by_id(client_id)
    jobs = (
        Job.objects.filter(client=client, status__in=CLIENT_VALID_STATUSES)
        .select_related("segregation_type", "segregation_type__category", "booking")
        .prefetch_related("employees")
    )
    return jobs


def get_jobs_against_job_employees(job_employees):
    return Job.objects.filter(id__in=job_employees.values_list("job_id", flat=True))


def get_job_hours(job):
    return (
        job.no_of_hours
        if job.segregation_type.job_type == JobType.HOURLY.value
        else job.segregation_type.no_of_hours
    )


def get_employee_earning_against_job(job, employee_id):
    job_employee = job.employees.filter(id=employee_id).first()

    no_of_hours = get_job_hours(job)

    if job_employee.payment_type == EmployeePaymentType.HOURLY.value:
        earning = job_employee.payment_type_additional_pay * int(no_of_hours)
    elif job_employee.payment_type == EmployeePaymentType.PERCENTAGE_PER_JOB.value:
        earning = (job_employee.payment_type_additional_pay * job.price) / 100
    else:
        earning = None

    return earning


def get_job_data(job, category_hierarchy, earning=None):
    job_info = {
        "job_id": job.id,
        "category": category_hierarchy[1] if category_hierarchy else None,
        "subcategory": (category_hierarchy[0] if len(category_hierarchy) > 1 else None),
        "price": job.price,
        "address": job.address,
        "status": (
            "Upcoming"
            if job.status == JobStatus.EMPLOYEE_ACCEPTED.value
            or job.status == JobStatus.ESCALATED_TO_COORDINATOR.value
            else job.status
        ),
        "date": job.booking.date if hasattr(job, "booking") else None,
        "start_time": (job.booking.start_time if hasattr(job, "booking") else None),
        "employee_count": job.employees.count(),
        "earnings": (earning if job.status == JobStatus.COMPLETED.value else None),
        "estimated_complete_time": get_job_hours(job),
        "employees": [
            {
                "first_name": employee.first_name,
                "phone_number": str(employee.phone_number),
            }
            for employee in job.employees.all()
        ],
    }
    return job_info


def filter_jobs_by_segregation_type_and_employees(segregation_type_id, employee_ids):
    jobs = Job.objects.filter(
        segregation_type_id=segregation_type_id, employees__in=employee_ids
    ).distinct()

    return jobs


def get_job_employees_from_employee_id(employee_id):
    return JobEmployee.objects.filter(employee_id=employee_id).select_related("job")


def get_job_employees_from_employee_id_and_status(employee_id, status):
    status_filtered_job_employee = JobEmployee.objects.filter(
        employee=employee_id, status__in=status
    ).select_related("job")
    jobs = [job_employee.job for job_employee in status_filtered_job_employee]
    return jobs


def get_job_with_job_employees_by_id(id):

    job = (
        Job.objects.filter(id=id)
        .prefetch_related(
            Prefetch(
                "jobemployee_set",
                queryset=JobEmployee.objects.filter(
                    status=EmployeeJobStatus.EMPLOYEE_ACCEPTED.value
                ),
                to_attr="job_employees",
            )
        )
        .first()
    )

    if job is None:
        raise Exception(JobResponse.JOB_404_NOT_FOUND)

    if not hasattr(job, "job_employees"):
        job.job_employees = []

    return job
