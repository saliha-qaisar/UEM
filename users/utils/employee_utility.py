import json
from calendar import monthrange
from collections import defaultdict
from typing import Dict, List, Tuple
from django.db.models import Avg, Count
from datetime import date, datetime, timedelta
from django.forms import ValidationError
from dateutil.relativedelta import relativedelta
from django.contrib.contenttypes.models import ContentType

from users.enums import DeliveryWorkerSkill, UserTypes

from users.models.skill import Skill
from users.enums import DeliveryWorkerSkill, UserTypes
from jobs.enums import (
    JobStatus,
    EmployeeJobStatus,
    RefundStatus,
    RefundItemType,
)
from jobs.models import JobEmployee, RefundItem
from inventories.models import StatusHistory


def validate_employee_request(
    request,
    additional_required_keys=None,
    additional_optional_keys=None,
    partial=False,
    user_type=UserTypes.EMPLOYEE,
):
    from jobs.utils.request_utility import validate_request_keys
    from jobs.utils.shift_utility import check_overlap_shifts

    # Common optional keys
    common_optional_keys = {
        "reporting_to",
        "base_salary",
        "payment_type_additional_pay",
        "type",
        "gender",
        "email",
    }

    # Common required keys
    common_required_keys = {
        "skills",
        "effective_date",
        "shifts",
        "payment_type",
        "first_name",
        "phone_number",
    }
    if user_type == UserTypes.EMPLOYEE:
        common_required_keys.add("last_name")

    if partial:
        common_optional_keys.update(common_required_keys)
        common_required_keys = None

    required_keys = set(common_required_keys) if common_required_keys else set()
    if additional_required_keys:
        required_keys.update(additional_required_keys)

    optional_keys = set(common_optional_keys)
    if additional_optional_keys:
        optional_keys.update(additional_optional_keys)

    validate_request_keys(
        request, required_keys=required_keys, optional_keys=optional_keys
    )

    # Validate skills
    if "skills" in request:
        if request.get("skills") in [None, "[]", ""]:
            raise ValidationError("Please select at least one skill.")
        skills = json.loads(request["skills"])
        for skill in skills:
            skill = Skill.objects.get(id=skill)
            if (
                skill.name == DeliveryWorkerSkill.DELIVERY_WORKER.value
                and len(skills) > 1
            ):
                raise ValidationError(
                    "Delivery Supervisor skill is not allowed with any other skills."
                )

    # Validate shifts
    if "shifts" in request:
        if request.get("shifts") in [None, "[]", ""]:
            raise ValidationError("Please add at least one shift.")
        shifts = json.loads(request["shifts"])
        check_overlap_shifts(shifts)

    # Validate effective date
    if "effective_date" in request:
        effective_date = request["effective_date"]
        effective_date = datetime.strptime(effective_date, "%Y-%m-%d").date()
        if effective_date < datetime.now().date():
            raise ValidationError("Effective date cannot be in past.")


def get_employee_or_service_provider(employee_id):
    try:
        from users.models import Employee, ServiceProvider

        target_emp = None
        target_emp = Employee.objects.get(id=employee_id)
        if target_emp._get_user_type() == UserTypes.SERVICE_PROVIDER.value:
            target_emp = ServiceProvider.objects.get(id=employee_id)
        return target_emp
    except Exception as e:
        return Exception("Invalid employee or service provider ID.")


def get_available_employees_for_slot(job):
    """
    Returns a list of employees whose shift includes the given time slot on the specified date,
    and who possess the required skills for the job.

    This function is used to filter valid employees based on required skills and job booking details
    such as start time, end time, and date.

    Args:
        job (Job): The job for which employees are to be filtered.

    Returns:
        List[Employee]: A list of employees available during the given slot and matching the skill criteria.
    """

    available_employees = []
    from jobs.utils import get_job_hours, get_shift_for_employee_on_date
    from users.models import Employee

    start_time = job.booking.start_time
    slot_date = job.booking.date
    start_datetime = datetime.combine(slot_date, start_time)
    job_duration = timedelta(hours=int(get_job_hours(job)))
    end_datetime = start_datetime + job_duration

    slot_start = start_datetime.time()
    slot_end = end_datetime.time()
    skills = job.segregation_type.skills.all()

    employees = Employee.objects.filter(
        serviceprovider__isnull=True, is_active=True, skills__in=skills
    ).distinct()

    for employee in employees:
        try:
            shift_timings = get_shift_for_employee_on_date(
                given_date=slot_date, employee=employee, only_shift=True
            )

            if not shift_timings:
                continue

            for shift_str in shift_timings:
                try:
                    shift_start_str, shift_end_str = shift_str.split(" - ")
                    shift_start = datetime.strptime(
                        shift_start_str.strip(), "%H:%M"
                    ).time()
                    shift_end = datetime.strptime(shift_end_str.strip(), "%H:%M").time()

                    if shift_start <= slot_start and slot_end <= shift_end:
                        available_employees.append(employee)
                        break

                except ValueError:
                    raise Exception("Invalid shift time format.")

        except Exception as e:
            raise Exception(e)

    return available_employees


def get_dynamic_date_range(num_months: int) -> Tuple[date, date]:
    """
    Calculate date range based on number of months.
    For months parameter from API (1, 2, 3, 6, 12).
    """
    today = date.today()

    if num_months == 1:
        start_date = today.replace(day=1)
        _, last_day = monthrange(today.year, today.month)
        end_date = today.replace(day=last_day)
    elif num_months == 12:
        start_date = date(today.year, 1, 1)
        end_date = today
    elif num_months > 1:
        end_date = today
        start_date = today - relativedelta(months=num_months - 1)
        start_date = start_date.replace(day=1)
    else:
        raise ValueError(f"Invalid num_months: {num_months}")

    return start_date, end_date


def calculate_employee_refund_share(
    employee, start_date: date, end_date: date
) -> Tuple[float, int, List[Dict]]:
    """
    Calculate total refund amount for employee and return breakdown.
    """
    job_ids = (
        JobEmployee.objects.filter(
            employee=employee,
            status__in=[
                EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                EmployeeJobStatus.IN_PROGRESS.value,
                EmployeeJobStatus.COMPLETED.value,
            ],
            job__booking__date__gte=start_date,
            job__booking__date__lte=end_date,
        )
        .values_list('job_id', flat=True)
        .distinct()
    )

    if not job_ids:
        return 0.0, 0, []

    refund_items = RefundItem.objects.filter(
        refund__job_id__in=job_ids,
        refund__status=RefundStatus.PROCESSED.value,
        job__isnull=False,
    ).select_related('job', 'refund')

    total_refunded = 0.0
    refund_details = []
    refunded_job_ids = set()

    for refund_item in refund_items:
        job = refund_item.job
        num_employees = int(job.no_of_employees) if job.no_of_employees else 1

        if num_employees > 0:
            refund_amount = (
                float(refund_item.refund_amount) if refund_item.refund_amount else 0.0
            )
            employee_share = refund_amount / num_employees
            total_refunded += employee_share
            refunded_job_ids.add(job.id)

            refund_details.append(
                {
                    "job_id": job.id,
                    "refund_id": refund_item.refund.id,
                    "refund_item_id": refund_item.id,
                    "total_refund_amount": round(refund_amount, 2),
                    "employee_share": round(employee_share, 2),
                    "num_employees": num_employees,
                    "date": job.booking.date.isoformat(),
                }
            )

    return total_refunded, len(refunded_job_ids), refund_details


def get_revenue_trends_data(employee, start_date: date, end_date: date) -> List[Dict]:
    """
    Get daily revenue trends with both total_revenue and completed_revenue.
    """
    participating_statuses = [
        EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
        EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
        EmployeeJobStatus.IN_PROGRESS.value,
        EmployeeJobStatus.COMPLETED.value,
    ]

    all_jobs = JobEmployee.objects.filter(
        employee=employee,
        status__in=participating_statuses,
        job__booking__date__gte=start_date,
        job__booking__date__lte=end_date,
    ).select_related('job', 'job__booking')

    data_dict = defaultdict(lambda: {"total_revenue": 0.0, "completed_revenue": 0.0})

    for job_instance in all_jobs:
        job_instance = job_instance.job
        booking = job_instance.booking
        date_str = booking.date.isoformat()

        job_price = float(job_instance.price) if job_instance.price else 0.0
        num_employees = (
            int(job_instance.no_of_employees) if job_instance.no_of_employees else 1
        )

        if num_employees == 0:
            continue

        employee_revenue = job_price / num_employees

        data_dict[date_str]["total_revenue"] += employee_revenue

        if (
            job_instance.status == EmployeeJobStatus.COMPLETED.value
            and job_instance.status == JobStatus.COMPLETED.value
        ):
            data_dict[date_str]["completed_revenue"] += employee_revenue

    return [
        {
            "date": date_str,
            "total_revenue": round(values["total_revenue"], 2),
            "completed_revenue": round(values["completed_revenue"], 2),
        }
        for date_str, values in sorted(data_dict.items())
        if values["total_revenue"] > 0.0 or values["completed_revenue"] > 0.0
    ]


def get_accepted_jobs_chart_data(
    employee, start_date: date, end_date: date
) -> List[Dict]:
    """
    Get chart data for accepted jobs from JobEmployee.
    """
    accepted_statuses = [
        EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
        EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
        EmployeeJobStatus.IN_PROGRESS.value,
        EmployeeJobStatus.COMPLETED.value,
    ]

    accepted_jobs = (
        JobEmployee.objects.filter(
            employee=employee,
            status__in=accepted_statuses,
            job__booking__date__gte=start_date,
            job__booking__date__lte=end_date,
        )
        .values('job__booking__date')
        .annotate(count=Count('id'))
        .order_by('job__booking__date')
    )

    return [
        {"date": entry['job__booking__date'].isoformat(), "count": entry['count']}
        for entry in accepted_jobs
    ]


def get_completed_jobs_chart_data(
    employee, start_date: date, end_date: date
) -> List[Dict]:
    """
    Get chart data for completed jobs from JobEmployee.
    """
    completed_status = EmployeeJobStatus.COMPLETED.value

    completed_jobs = (
        JobEmployee.objects.filter(
            employee=employee,
            status=completed_status,
            job__booking__date__gte=start_date,
            job__booking__date__lte=end_date,
        )
        .values('job__booking__date')
        .annotate(count=Count('id'))
        .order_by('job__booking__date')
    )

    return [
        {"date": entry['job__booking__date'].isoformat(), "count": entry['count']}
        for entry in completed_jobs
    ]


def get_jobs_chart_data(employee, start_date: date, end_date: date) -> List[Dict]:
    """
    Get combined chart data for accepted and completed jobs.
    """
    accepted_data = get_accepted_jobs_chart_data(employee, start_date, end_date)
    completed_data = get_completed_jobs_chart_data(employee, start_date, end_date)

    date_dict = {}

    for entry in accepted_data:
        date_dict[entry["date"]] = {
            "accepted_count": entry["count"],
            "completed_count": 0,
        }

    for entry in completed_data:
        if entry["date"] in date_dict:
            date_dict[entry["date"]]["completed_count"] = entry["count"]
        else:
            date_dict[entry["date"]] = {
                "accepted_count": 0,
                "completed_count": entry["count"],
            }

    return [
        {
            "date": date,
            "accepted_count": data["accepted_count"],
            "completed_count": data["completed_count"],
        }
        for date, data in sorted(date_dict.items())
        if data["accepted_count"] > 0 or data["completed_count"] > 0
    ]


def calculate_performance_metrics(employee, start_date: date, end_date: date) -> Dict:
    """
    Calculate performance metrics for an employee within date range.
    """
    base_query = JobEmployee.objects.filter(
        employee=employee,
        job__booking__date__gte=start_date,
        job__booking__date__lte=end_date,
    ).select_related('job', 'job__booking')

    status_counts = (
        base_query.values('status')
        .annotate(count=Count('id'))
        .values('status', 'count')
    )

    status_dict = {item['status']: item['count'] for item in status_counts}

    total_jobs = (
        base_query.filter(
            status__in=[
                EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                EmployeeJobStatus.IN_PROGRESS.value,
                EmployeeJobStatus.COMPLETED.value,
            ]
        )
        .values_list('job_id', flat=True)
        .distinct()
        .count()
    )

    accepted_jobs = (
        status_dict.get(EmployeeJobStatus.EMPLOYEE_ACCEPTED.value, 0)
        + status_dict.get(EmployeeJobStatus.EMPLOYEE_ARRIVING.value, 0)
        + status_dict.get(EmployeeJobStatus.IN_PROGRESS.value, 0)
        + status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)
    )

    jobs_rejected = status_dict.get(EmployeeJobStatus.EMPLOYEE_REJECTED.value, 0)

    jobs_cancelled = (
        base_query.filter(job__status=JobStatus.CANCELLED.value)
        .values_list('job_id', flat=True)
        .distinct()
        .count()
    )

    acceptance_rate = 0.0
    if total_jobs > 0:
        acceptance_rate = round((accepted_jobs / total_jobs) * 100, 2)

    completed_jobs = status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)

    completion_rate = 0.0
    if total_jobs > 0:
        completion_rate = round((completed_jobs / total_jobs) * 100, 2)

    rating_data = base_query.filter(
        status=EmployeeJobStatus.COMPLETED.value, job__rating__isnull=False
    ).aggregate(avg_rating=Avg('job__rating'))

    average_client_rating = (
        round(float(rating_data['avg_rating']), 2) if rating_data['avg_rating'] else 0.0
    )

    jobs_chart = get_jobs_chart_data(employee, start_date, end_date)

    return {
        "total_jobs": total_jobs,
        "accepted_jobs": accepted_jobs,
        "jobs_rejected": jobs_rejected,
        "jobs_cancelled": jobs_cancelled,
        "acceptance_rate": acceptance_rate,
        "completion_rate": completion_rate,
        "average_client_rating": average_client_rating,
        "jobs_chart": jobs_chart,
    }


def calculate_revenue_metrics(employee, start_date: date, end_date: date) -> Dict:
    """
    Calculate revenue metrics including refunds.
    Removed: service_type, job_status parameters
    Added: completed_revenue, total_revenue split, revenue_trends, refund_details
    """
    participating_statuses = [
        EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
        EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
        EmployeeJobStatus.IN_PROGRESS.value,
        EmployeeJobStatus.COMPLETED.value,
    ]

    all_jobs = JobEmployee.objects.filter(
        employee=employee,
        status__in=participating_statuses,
        job__booking__date__gte=start_date,
        job__booking__date__lte=end_date,
    ).select_related('job', 'job__booking')

    total_revenue = 0.0
    completed_revenue = 0.0
    completed_jobs_count = 0

    for je in all_jobs:
        job = je.job
        job_price = float(job.price) if job.price else 0.0
        num_employees = int(job.no_of_employees) if job.no_of_employees else 1

        if num_employees == 0:
            continue

        employee_revenue = job_price / num_employees
        total_revenue += employee_revenue

        if (
            je.status == EmployeeJobStatus.COMPLETED.value
            and job.status == JobStatus.COMPLETED.value
        ):
            completed_revenue += employee_revenue
            completed_jobs_count += 1

    revenue_per_job = 0.0
    if completed_jobs_count > 0:
        revenue_per_job = round(total_revenue / completed_jobs_count, 2)

    refunded_amount, refunded_jobs_count, refund_details = (
        calculate_employee_refund_share(employee, start_date, end_date)
    )

    net_revenue = round(total_revenue - refunded_amount, 2)

    revenue_trends = get_revenue_trends_data(employee, start_date, end_date)

    return {
        "total_revenue": round(total_revenue, 2),
        "revenue_per_job": revenue_per_job,
        "completed_jobs_count": completed_jobs_count,
        "refunded_amount": round(refunded_amount, 2),
        "refunded_jobs_count": refunded_jobs_count,
        "net_revenue": net_revenue,
        "revenue_trends": revenue_trends,
        "refund_details": refund_details,
    }


def calculate_worker_summary(employee, start_date: date, end_date: date) -> Dict:
    """
    Calculate summary metrics for worker list.
    Simplified version without charts.
    Includes net_revenue after refunds.
    """
    base_query = JobEmployee.objects.filter(
        employee=employee,
        job__booking__date__gte=start_date,
        job__booking__date__lte=end_date,
    ).select_related('job', 'job__booking')

    status_counts = (
        base_query.values('status')
        .annotate(count=Count('id'))
        .values('status', 'count')
    )

    status_dict = {item['status']: item['count'] for item in status_counts}

    total_jobs = (
        base_query.filter(
            status__in=[
                EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                EmployeeJobStatus.IN_PROGRESS.value,
                EmployeeJobStatus.COMPLETED.value,
            ]
        )
        .values_list('job_id', flat=True)
        .distinct()
        .count()
    )

    accepted_jobs = (
        status_dict.get(EmployeeJobStatus.EMPLOYEE_ACCEPTED.value, 0)
        + status_dict.get(EmployeeJobStatus.EMPLOYEE_ARRIVING.value, 0)
        + status_dict.get(EmployeeJobStatus.IN_PROGRESS.value, 0)
        + status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)
    )

    completed_jobs = status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)

    completed_job_employees = base_query.filter(
        status=EmployeeJobStatus.COMPLETED.value, job__status=JobStatus.COMPLETED.value
    )

    total_revenue = 0.0
    for je in completed_job_employees:
        job = je.job
        num_employees = int(job.no_of_employees) if job.no_of_employees else 1
        if num_employees > 0:
            job_price = float(job.price) if job.price else 0.0
            employee_revenue = job_price / num_employees
            total_revenue += employee_revenue

    refunded_amount, _, _ = calculate_employee_refund_share(
        employee, start_date, end_date
    )
    net_revenue = round(total_revenue - refunded_amount, 2)

    return {
        "total_jobs": total_jobs,
        "accepted_jobs": accepted_jobs,
        "completed_jobs": completed_jobs,
        "total_revenue": round(total_revenue, 2),
        "net_revenue": net_revenue,
    }
