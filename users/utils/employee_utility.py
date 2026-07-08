import json
from calendar import monthrange
from collections import defaultdict
from typing import Dict, List, Tuple
from django.db.models import Avg, Count
from datetime import date, datetime, timedelta
from django.forms import ValidationError
from dateutil.relativedelta import relativedelta
from django.contrib.contenttypes.models import ContentType
from jobs.enums import AddsOnType, AddsOnStatus, InvoiceType
from users.enums import DeliveryWorkerSkill, UserTypes
from users.constants import PARTICIPATING_STATUSES, PARTICIPATING_STATUSES_TOTAL_JOBS
from django.db.models import QuerySet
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


def fetch_job_employee_data(employee, start_date: date, end_date: date) -> QuerySet:
    """
    Fetch all JobEmployee records for an employee within the date range.
    """
    return JobEmployee.objects.filter(
        employee=employee,
        job__booking__date__gte=start_date,
        job__booking__date__lte=end_date,
    ).select_related("job", "job__booking")


from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from typing import Tuple


def get_dynamic_date_range(num_months: int) -> Tuple[date, date]:
    """
    Calculate date range based on number of months, excluding the current month for 3 and 6,
    and using the previous complete month for -1.
    """
    today = date.today()
    try:
        if num_months == -1:
            first_day_current_month = today.replace(day=1)
            end_date = first_day_current_month - timedelta(days=1)
            start_date = end_date.replace(day=1)

        elif num_months == 1:
            start_date = today.replace(day=1)
            end_date = today

        elif num_months == 3:
            end_date = (today - relativedelta(months=1)).replace(day=1) - timedelta(
                days=1
            )
            start_date = (end_date - relativedelta(months=2)).replace(day=1)

        elif num_months == 6:
            end_date = (today - relativedelta(months=1)).replace(day=1) - timedelta(
                days=1
            )
            start_date = (end_date - relativedelta(months=5)).replace(day=1)

        elif num_months == 12:
            start_date = date(today.year, 1, 1)
            end_date = today

        elif num_months > 1:
            end_date = (today - relativedelta(months=1)).replace(day=1) - timedelta(
                days=1
            )
            start_date = (end_date - relativedelta(months=num_months - 2)).replace(
                day=1
            )

        else:
            raise ValueError(f"Invalid num_months: {num_months}")

        return start_date, end_date
    except Exception as e:
        raise ValueError(f"Failed to calculate date range: {str(e)}")


def calculate_employee_refund_share(
    employee, start_date: date, end_date: date, job_employees: QuerySet
) -> Tuple[float, int, List[Dict]]:
    """
    Calculate total refund amount for employee and return breakdown.
    """
    job_ids = (
        job_employees.filter(status__in=PARTICIPATING_STATUSES)
        .values_list("job_id", flat=True)
        .distinct()
    )

    if not job_ids:
        return 0.0, 0, []

    refund_items = RefundItem.objects.filter(
        refund__job_id__in=job_ids,
        refund__status=RefundStatus.PROCESSED.value,
        job__isnull=False,
    ).select_related("job", "refund")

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
            employee_share = round(refund_amount / num_employees, 2)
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


def aggregate_data_by_period(
    data_dict: dict, num_months: int, start_date: date, end_date: date
) -> dict:
    """
    Aggregate data based on the time period without using date labels function.
    """
    aggregated = defaultdict(lambda: defaultdict(float))
    today = date.today()
    if num_months == -1:
        first_day_current_month = today.replace(day=1)
        end_date_prev_month = first_day_current_month - timedelta(days=1)
        start_date_prev_month = end_date_prev_month.replace(day=1)

        current = start_date_prev_month
        while current <= end_date_prev_month:
            label = str(current.day)
            aggregated[label] = defaultdict(float)

            date_str = current.isoformat()
            if date_str in data_dict:
                for key, value in data_dict[date_str].items():
                    aggregated[label][key] += value

            current += timedelta(days=1)

    elif num_months == 1:
        _, last_day = monthrange(end_date.year, end_date.month)
        for day in range(1, last_day + 1):
            sample_date = date(end_date.year, end_date.month, day)
            if start_date <= sample_date <= end_date:
                aggregated[str(day)] = defaultdict(float)

        current = start_date
        while current <= end_date:
            date_str = current.isoformat()
            if date_str in data_dict:
                label = str(current.day)
                for key, value in data_dict[date_str].items():
                    aggregated[label][key] += value
            current += timedelta(days=1)

    elif num_months == 2:
        sample_days = [1, 5, 10, 12, 15, 18, 20, 23, 25, 28, 31]
        _, last_day = monthrange(end_date.year, end_date.month)
        if last_day > 28 and last_day not in sample_days:
            sample_days.append(last_day)
        sample_days.sort()

        for day in sample_days:
            sample_date = (
                date(end_date.year, end_date.month, day) if day <= last_day else None
            )
            if sample_date and start_date <= sample_date <= end_date:
                aggregated[str(day)] = defaultdict(float)

        current = start_date
        while current <= end_date:
            date_str = current.isoformat()
            if date_str in data_dict:
                closest_day = min(
                    sample_days,
                    key=lambda x: (
                        abs(x - current.day) if x >= current.day else float("inf")
                    ),
                )
                if closest_day != float("inf"):
                    closest_date = date(current.year, current.month, closest_day)
                    if start_date <= closest_date <= end_date:
                        label = str(closest_day)
                        for key, value in data_dict[date_str].items():
                            aggregated[label][key] += value
            current += timedelta(days=1)

    elif num_months == 3:
        num_weeks = ((end_date - start_date).days // 7) + 1
        for week in range(1, num_weeks + 1):
            label = f"Week {week}"
            aggregated[label] = defaultdict(float)
        current = start_date
        while current <= end_date:
            days_diff = (current - start_date).days
            week_num = (days_diff // 7) + 1
            week_label = f"Week {week_num}"
            date_str = current.isoformat()
            if date_str in data_dict:
                for key, value in data_dict[date_str].items():
                    aggregated[week_label][key] += value
            current += timedelta(days=1)

    else:
        current = start_date
        seen_months = set()
        while current <= end_date:
            month_label = current.strftime("%b")
            if month_label not in seen_months:
                aggregated[month_label] = defaultdict(float)
                seen_months.add(month_label)
            current += timedelta(days=1)
        current = start_date
        while current <= end_date:
            month_label = current.strftime("%b")
            date_str = current.isoformat()
            if date_str in data_dict:
                for key, value in data_dict[date_str].items():
                    aggregated[month_label][key] += value
            current += timedelta(days=1)

    return aggregated


def get_revenue_trends_data(
    employee, start_date: date, end_date: date, job_employees: QuerySet, num_months: int
) -> list[dict]:
    """
    Get revenue trends with aggregation based on time period, accounting for refunds.
    """
    refunded_amount, _, refund_details = calculate_employee_refund_share(
        employee, start_date, end_date, job_employees
    )

    refund_by_date = defaultdict(float)
    for refund in refund_details:
        date_str = refund["date"]
        refund_by_date[date_str] += refund["employee_share"]

    all_jobs = job_employees.filter(
        status=EmployeeJobStatus.COMPLETED.value, job__status=JobStatus.COMPLETED.value
    )
    data_dict = defaultdict(lambda: {"total_revenue": 0.0, "completed_revenue": 0.0})

    for job_instance in all_jobs:
        job = job_instance.job
        booking = job.booking
        date_str = booking.date.isoformat()
        job_price = float(job.price) if job.price else 0.0
        num_employees = int(job.no_of_employees) if job.no_of_employees else 1

        if num_employees == 0:
            continue

        employee_revenue = job_price / num_employees

        add_on_hours = job.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value, status__in=[AddsOnStatus.PAID.value]
        ).first()

        if add_on_hours:
            hours_invoice = add_on_hours.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()

            if hours_invoice and hours_invoice.service_price:
                hours_price = float(hours_invoice.service_price)
                employee_revenue += hours_price / num_employees

        add_on_service = job.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value, status__in=[AddsOnStatus.PAID.value]
        ).first()

        if add_on_service:
            service_invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()

            if service_invoice and service_invoice.service_price:
                service_price = float(service_invoice.service_price)

                addon_num_employees = (
                    int(add_on_service.no_of_employees)
                    if add_on_service.no_of_employees
                    else num_employees
                )

                if addon_num_employees > 0:
                    employee_revenue += service_price / addon_num_employees

        data_dict[date_str]["total_revenue"] += employee_revenue
        refunded = refund_by_date.get(date_str, 0.0)
        data_dict[date_str]["completed_revenue"] += employee_revenue - refunded

    aggregated = aggregate_data_by_period(data_dict, num_months, start_date, end_date)
    return [
        {
            "date": date_label,
            "total": round(values.get("total_revenue", 0.0), 2),
            "net": round(values.get("completed_revenue", 0.0), 2),
        }
        for date_label, values in sorted(
            aggregated.items(), key=lambda x: list(aggregated.keys()).index(x[0])
        )
    ]


def get_jobs_chart_data(
    employee, start_date: date, end_date: date, job_employees: QuerySet, num_months: int
) -> list[dict]:
    """
    Get combined chart data for accepted and completed jobs with aggregation.
    """

    accepted_jobs = (
        job_employees.filter(status__in=PARTICIPATING_STATUSES)
        .values("job__booking__date")
        .annotate(count=Count("id"))
        .order_by("job__booking__date")
    )
    completed_jobs = (
        job_employees.filter(
            status=EmployeeJobStatus.COMPLETED.value,
            job__status=JobStatus.COMPLETED.value,
        )
        .values("job__booking__date")
        .annotate(count=Count("id"))
        .order_by("job__booking__date")
    )
    date_dict = defaultdict(lambda: {"accepted_count": 0, "completed_count": 0})
    for entry in accepted_jobs:
        date_str = entry["job__booking__date"].isoformat()
        date_dict[date_str]["accepted_count"] = entry["count"]
    for entry in completed_jobs:
        date_str = entry["job__booking__date"].isoformat()
        date_dict[date_str]["completed_count"] = entry["count"]
    aggregated = aggregate_data_by_period(date_dict, num_months, start_date, end_date)
    return [
        {
            "date": date_label,
            "assigned": int(values.get("accepted_count", 0)),
            "completed": int(values.get("completed_count", 0)),
        }
        for date_label, values in sorted(
            aggregated.items(), key=lambda x: list(aggregated.keys()).index(x[0])
        )
    ]


def calculate_performance_metrics(
    employee, start_date: date, end_date: date, job_employees: QuerySet, num_months: int
) -> dict:
    """
    Calculate performance metrics for an employee within date range.
    """
    status_counts = (
        job_employees.values("status")
        .annotate(count=Count("id"))
        .values("status", "count")
    )
    status_dict = {item["status"]: item["count"] for item in status_counts}
    total_jobs = (
        job_employees.filter(status__in=PARTICIPATING_STATUSES_TOTAL_JOBS)
        .values_list("job_id", flat=True)
        .distinct()
        .count()
    )
    jobs_rejected = status_dict.get(EmployeeJobStatus.EMPLOYEE_REJECTED.value, 0)
    jobs_cancelled = status_dict.get(EmployeeJobStatus.CANCELLED.value, 0)
    accepted_jobs = status_dict.get(
        EmployeeJobStatus.EMPLOYEE_ACCEPTED.value, 0
    ) + status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)
    acceptance_rate = 0.0
    if total_jobs > 0:
        acceptance_rate = round((accepted_jobs / total_jobs) * 100, 2)
    completed_jobs = status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)
    completion_rate = 0.0
    if total_jobs > 0:
        completion_rate = round((completed_jobs / total_jobs) * 100, 2)
    rating_data = job_employees.filter(
        status=EmployeeJobStatus.COMPLETED.value, job__rating__isnull=False
    ).aggregate(avg_rating=Avg("job__rating"))
    average_client_rating = (
        round(float(rating_data["avg_rating"]), 2) if rating_data["avg_rating"] else 0.0
    )
    jobs_chart = get_jobs_chart_data(
        employee, start_date, end_date, job_employees, num_months
    )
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


def calculate_revenue_metrics(
    employee, start_date: date, end_date: date, job_employees: QuerySet, num_months: int
) -> dict:
    """
    Calculate performance metrics including base job revenue, add-on hours, and add-on services.
    """
    all_jobs = job_employees.filter(
        status=EmployeeJobStatus.COMPLETED.value, job__status=JobStatus.COMPLETED.value
    )
    total_revenue = 0.0
    completed_jobs_count = 0

    for je in all_jobs:
        job = je.job
        job_price = float(job.price) if job.price else 0.0
        num_employees = int(job.no_of_employees) if job.no_of_employees else 1
        if num_employees == 0:
            continue

        employee_revenue = job_price / num_employees

        add_on_hours = job.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value, status__in=[AddsOnStatus.PAID.value]
        ).first()

        if add_on_hours:
            hours_invoice = add_on_hours.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_HOURS.value
            ).first()

            if hours_invoice and hours_invoice.service_price:
                hours_price = float(hours_invoice.service_price)
                employee_revenue += hours_price / num_employees

        add_on_service = job.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value, status__in=[AddsOnStatus.PAID.value]
        ).first()

        if add_on_service:
            service_invoice = add_on_service.add_on_invoice.filter(
                invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
            ).first()

            if service_invoice and service_invoice.service_price:
                service_price = float(service_invoice.service_price)

                addon_num_employees = (
                    int(add_on_service.no_of_employees)
                    if add_on_service.no_of_employees
                    else num_employees
                )

                if addon_num_employees > 0:
                    employee_revenue += service_price / addon_num_employees

        total_revenue += round(employee_revenue, 2)
        completed_jobs_count += 1

    revenue_per_job = 0.0
    if completed_jobs_count > 0:
        revenue_per_job = round(total_revenue / completed_jobs_count, 2)

    refunded_amount, refunded_jobs_count, refund_details = (
        calculate_employee_refund_share(employee, start_date, end_date, job_employees)
    )
    net_revenue = round(total_revenue - refunded_amount, 2)
    revenue_trends = get_revenue_trends_data(
        employee, start_date, end_date, job_employees, num_months
    )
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


def calculate_worker_summary(
    employee, start_date: date, end_date: date, job_employees: QuerySet
) -> Dict:
    """
    Calculate summary metrics for worker list.
    """
    status_counts = (
        job_employees.values("status")
        .annotate(count=Count("id"))
        .values("status", "count")
    )

    status_dict = {item["status"]: item["count"] for item in status_counts}

    total_jobs = (
        job_employees.filter(status__in=PARTICIPATING_STATUSES)
        .values_list("job_id", flat=True)
        .distinct()
        .count()
    )
    jobs_rejected = status_dict.get(EmployeeJobStatus.EMPLOYEE_REJECTED.value, 0)
    jobs_cancelled = (
        job_employees.filter(job__status=JobStatus.CANCELLED.value)
        .values_list("job_id", flat=True)
        .distinct()
        .count()
    )
    accepted_jobs = status_dict.get(
        EmployeeJobStatus.EMPLOYEE_ACCEPTED.value, 0
    ) + status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)

    completed_jobs = status_dict.get(EmployeeJobStatus.COMPLETED.value, 0)

    completed_job_employees = job_employees.filter(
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
        employee, start_date, end_date, job_employees
    )
    net_revenue = round(total_revenue - refunded_amount, 2)

    return {
        "total_jobs": total_jobs,
        "accepted_jobs": accepted_jobs,
        "completed_jobs": completed_jobs,
        "total_revenue": round(total_revenue, 2),
        "net_revenue": net_revenue,
    }
