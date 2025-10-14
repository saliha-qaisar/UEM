from datetime import datetime, timedelta, date
from typing import Dict, List, Tuple, Union
from calendar import monthrange

from django.db.models import Q, Sum
from users.models import Employee
from users.models.service_provider import ServiceProvider
from users.enums import EmployeePaymentType, LeavesPaymentType
from jobs.models import Job, JobEmployee, Booking
from jobs.enums import JobStatus, EmployeeJobStatus
from users.models.availed_leave import AvailedLeave
from users.models.payroll import Payroll
from users.models.payroll_stats import PayrollStats
from users.enums import PayrollType, PayrollStatus
import logging


def get_month_date_range(start_date: date) -> Tuple[date, date]:
    """
    Get the start and end date of the month for the given start_date.
    """
    month_start = start_date.replace(day=1)

    _, last_day = monthrange(start_date.year, start_date.month)
    month_end = start_date.replace(day=last_day)

    return month_start, month_end


def get_shift_days_count(
    employee: Union[Employee, ServiceProvider], start_date: date
) -> Dict[str, int]:
    """
    Count how many times each shift day occurs in the payroll month.
    """
    if not employee.shifts:
        return {
            'monday': 0,
            'tuesday': 0,
            'wednesday': 0,
            'thursday': 0,
            'friday': 0,
            'saturday': 0,
            'sunday': 0,
        }

    month_start, month_end = get_month_date_range(start_date)
    shifts = employee.shifts
    day_counts = {
        'monday': 0,
        'tuesday': 0,
        'wednesday': 0,
        'thursday': 0,
        'friday': 0,
        'saturday': 0,
        'sunday': 0,
    }

    current_date = month_start
    while current_date <= month_end:
        day_name = current_date.strftime('%A').lower()

        # Check if employee has shift on this day
        if shifts.get(day_name) and len(shifts[day_name]) > 0:
            day_counts[day_name] += 1

        current_date += timedelta(days=1)

    return day_counts


def get_total_working_days(
    employee: Union[Employee, ServiceProvider], start_date: date
) -> int:
    """
    Calculate total working days based on employee shifts in the payroll month.
    """
    day_counts = get_shift_days_count(employee, start_date)
    return sum(day_counts.values())


def get_unpaid_leave_days(
    employee: Union[Employee, ServiceProvider], start_date: date
) -> float:
    """
    Calculate total unpaid leave days in the payroll month.
    """
    try:
        month_start, month_end = get_month_date_range(start_date)
        unpaid_leaves = AvailedLeave.objects.filter(
            assigned_leave__employee=employee,
            assigned_leave__leave_type__payment=LeavesPaymentType.UNPAID.value,
            status='Approved',
            date__gte=month_start,
            date__lte=month_end,
        )

        total_unpaid_days = unpaid_leaves.aggregate(total=Sum('count'))['total'] or 0

        return float(total_unpaid_days)
    except Exception:
        return 0.0


from datetime import timedelta


def get_unpaid_leave_dates(
    employee: Union[Employee, ServiceProvider], start_date: date, end_date: date
) -> set:
    """
    Get all dates where employee has unpaid leave between start_date and end_date.
    Returns a set of dates.
    """
    try:
        unpaid_leaves = AvailedLeave.objects.filter(
            assigned_leave__employee=employee,
            assigned_leave__leave_type__payment=LeavesPaymentType.UNPAID.value,
            status='Approved',
            start_date__lte=end_date,
            end_date__gte=start_date,
        )

        leave_dates = set()
        for leave in unpaid_leaves:
            current = max(leave.start_date, start_date)
            last = min(leave.end_date, end_date)
            while current <= last:
                leave_dates.add(current)
                current += timedelta(days=1)

        return leave_dates
    except Exception:
        return set()


def get_job_date_range(job_start_date: date, num_days: float) -> List[date]:
    """
    Get all dates that a job spans.
    For example, if job starts Oct 10 and is 2.5 days, returns [Oct 10, Oct 11, Oct 12]
    """
    dates = []
    current_date = job_start_date
    days_to_cover = int(num_days) + (1 if num_days % 1 > 0 else 0)  # Round up

    for i in range(days_to_cover):
        dates.append(current_date + timedelta(days=i))

    return dates


def calculate_monthly_payroll(
    employee: Union[Employee, ServiceProvider], start_date: date
) -> Tuple[float, float, int, float, float]:
    """
    Calculate monthly payroll: Base Salary - (Base Salary ÷ Total Working Days × Unpaid Leave Days)
    """
    base_salary = float(employee.base_salary or 0)
    total_working_days = get_total_working_days(employee, start_date)
    unpaid_leave_days = get_unpaid_leave_days(employee, start_date)

    # Calculate total days in month for monthly payroll
    month_start, month_end = get_month_date_range(start_date)
    total_days_in_month = (month_end - month_start).days + 1

    if total_working_days == 0:
        deduction = 0.0
        net_salary = float(base_salary)
    else:
        deduction = round((base_salary / total_working_days) * unpaid_leave_days, 2)
        net_salary = round(base_salary - deduction, 2)

    return (net_salary, base_salary, total_days_in_month, unpaid_leave_days, deduction)


def calculate_daily_payroll(
    employee: Union[Employee, ServiceProvider], start_date: date
) -> Tuple[float, int, float, List[Dict], float, float]:
    """
    Calculate Daily Payroll for Employee
    """
    month_start, month_end = get_month_date_range(start_date)
    job_employees = JobEmployee.objects.filter(
        employee=employee,
        status=EmployeeJobStatus.COMPLETED.value,
        job__status=JobStatus.COMPLETED.value,
        job__booking__date__gte=month_start,
        job__booking__date__lte=month_end,
    ).select_related('job', 'job__booking')

    unpaid_leave_dates = get_unpaid_leave_dates(employee, month_start, month_end)

    gross_salary = 0.0
    total_days_worked = 0.0
    total_jobs = len(job_employees)
    job_details_list = []
    total_deduction = 0.0
    total_unpaid_leave_days = 0.0

    for je in job_employees:
        job = je.job
        try:
            booking = job.booking
            job_start_date = booking.date
            total_price = float(job.price or 0)
            num_employees = int(job.no_of_employees or 1)
            total_hours = float(job.no_of_hours or 0)

            if not (month_start <= job_start_date <= month_end):
                continue

            if total_hours == 0 or num_employees == 0:
                continue

            num_days_of_job = total_hours / 8.0
            num_days_per_employee = num_days_of_job / num_employees
            daily_rate_per_employee = total_price / num_days_of_job / num_employees

            job_dates = get_job_date_range(job_start_date, num_days_of_job)

            if not job_dates:
                continue

            leave_days = len([d for d in job_dates if d in unpaid_leave_dates])
            working_days = num_days_per_employee - leave_days

            if leave_days < num_days_per_employee:
                deduction_for_job = daily_rate_per_employee * leave_days
                payable_for_job = daily_rate_per_employee * working_days
                deduction_for_job = payable_for_job
            else:
                deduction_for_job = daily_rate_per_employee * leave_days
                payable_for_job = daily_rate_per_employee * working_days

            gross_salary += payable_for_job
            total_deduction += deduction_for_job
            total_unpaid_leave_days += leave_days
            total_days_worked += working_days

            if working_days <= 0:
                total_days_worked = working_days = payable_for_job = gross_salary = (
                    net_salary
                ) = 0

            job_details_list.append(
                {
                    "job_id": job.id,
                    "booking_id": booking.id,
                    "total_job_days": num_days_of_job,
                    "days_per_employee": num_days_per_employee,
                    "daily_rate": round(daily_rate_per_employee, 2),
                    "leave_days": leave_days,
                    "working_days": working_days,
                    "deducted_amount": round(deduction_for_job, 2),
                    "payable_amount": round(payable_for_job, 2),
                    "has_unpaid_leave": leave_days,
                }
            )

        except Exception:
            continue

    net_salary = round(gross_salary, 2)
    deduction = round(total_deduction, 2)

    return (
        net_salary,
        total_jobs,
        total_days_worked,
        job_details_list,
        total_unpaid_leave_days,
        deduction,
    )


def calculate_hourly_payroll(
    employee: Union[Employee, ServiceProvider], start_date: date
) -> Tuple[float, int, float, List[Dict], float, float]:
    """
    Returns: net_salary, total_jobs, total_hours_worked, job_details_list, unpaid_leave_days, deduction
    """

    month_start, month_end = get_month_date_range(start_date)
    job_employees = JobEmployee.objects.filter(
        employee=employee,
        status=EmployeeJobStatus.COMPLETED.value,
        job__status=JobStatus.COMPLETED.value,
        job__booking__date__gte=month_start,
        job__booking__date__lte=month_end,
    ).select_related('job', 'job__booking')

    unpaid_leave_dates = get_unpaid_leave_dates(employee, month_start, month_end)

    gross_salary = 0.0
    total_hours_worked = 0.0
    total_jobs = len(job_employees)
    job_details_list = []
    total_deduction = 0.0
    total_unpaid_leave_days = 0.0

    for je in job_employees:
        job = je.job
        try:
            booking = job.booking
            job_start_date = booking.date
            total_price = float(job.price or 0)
            num_employees = int(job.no_of_employees or 1)
            total_hours = float(job.no_of_hours or 0)

            if total_hours == 0 or num_employees == 0:
                continue

            hours_per_employee = total_hours / num_employees
            hourly_rate = total_price / total_hours

            num_days_of_job = total_hours / 8.0
            job_dates = get_job_date_range(job_start_date, num_days_of_job)

            if not job_dates:
                continue

            # Count how many of THIS EMPLOYEE's work days overlap with their leave dates
            leave_days_in_job = len([d for d in job_dates if d in unpaid_leave_dates])

            if leave_days_in_job > 0:

                leave_hours_per_employee = (
                    leave_days_in_job / len(job_dates)
                ) * hours_per_employee
                working_hours_per_employee = (
                    hours_per_employee - leave_hours_per_employee
                )

                deduction_for_job = hourly_rate * leave_hours_per_employee
                payable_for_job = hourly_rate * working_hours_per_employee

                gross_salary += payable_for_job
                total_deduction += deduction_for_job
                total_unpaid_leave_days += leave_days_in_job
                total_hours_worked += working_hours_per_employee

                job_details_list.append(
                    {
                        "job_id": job.id,
                        "booking_id": booking.id,
                        "total_job_hours": round(total_hours, 2),
                        "hours_per_employee": round(hours_per_employee, 2),
                        "hourly_rate": round(hourly_rate, 2),
                        "leave_days": leave_days_in_job,
                        "leave_hours": round(leave_hours_per_employee, 2),
                        "working_hours": round(working_hours_per_employee, 2),
                        "deducted_amount": round(deduction_for_job, 2),
                        "payable_amount": round(payable_for_job, 2),
                        "has_unpaid_leave": True,
                    }
                )
            else:
                payable_for_job = hourly_rate * hours_per_employee
                gross_salary += payable_for_job
                total_hours_worked += hours_per_employee

                job_details_list.append(
                    {
                        "job_id": job.id,
                        "booking_id": booking.id,
                        "total_job_hours": round(total_hours, 2),
                        "hours_per_employee": round(hours_per_employee, 2),
                        "hourly_rate": round(hourly_rate, 2),
                        "payable_amount": round(payable_for_job, 2),
                        "has_unpaid_leave": False,
                    }
                )

        except (Booking.DoesNotExist, AttributeError):
            continue

    net_salary = round(gross_salary, 2)
    deduction = round(total_deduction, 2)

    return (
        net_salary,
        total_jobs,
        total_hours_worked,
        job_details_list,
        total_unpaid_leave_days,
        deduction,
    )


def calculate_percentage_per_job_payroll(employee, start_date):
    """
    Returns: net_salary, total_jobs, job_details_list, unpaid_leave_days, deduction
    """
    percentage = float(employee.payment_type_additional_pay or 0)

    month_start, month_end = get_month_date_range(start_date)
    job_employees = JobEmployee.objects.filter(
        employee=employee,
        status=EmployeeJobStatus.COMPLETED.value,
        job__status=JobStatus.COMPLETED.value,
        job__booking__date__gte=month_start,
        job__booking__date__lte=month_end,
    ).select_related('job', 'job__booking')

    # Get all unpaid leave dates for the month
    unpaid_leave_dates = get_unpaid_leave_dates(employee, month_start, month_end)

    gross_salary = 0.0
    total_jobs = len(job_employees)
    job_details_list = []
    total_deduction = 0.0
    total_unpaid_leave_days = 0.0

    for je in job_employees:
        job = je.job
        try:
            booking = job.booking
            job_start_date = booking.date
            job_amount = float(job.price or 0)
            job_net = (job_amount * percentage) / 100

            # Get all dates this job spans
            num_days_of_job = job.no_of_hours / 8
            job_dates = get_job_date_range(job_start_date, num_days_of_job)

            # Count how many days have unpaid leave
            leave_days_in_job = len([d for d in job_dates if d in unpaid_leave_dates])

            if leave_days_in_job > 0:
                # Calculate proportional payment based on days worked
                leave_portion = leave_days_in_job / len(job_dates)
                working_portion = 1 - leave_portion

                deduction_for_job = job_net * leave_portion
                payable_for_job = job_net * working_portion

                gross_salary += payable_for_job
                total_deduction += deduction_for_job
                total_unpaid_leave_days += leave_portion

                job_details_list.append(
                    {
                        "job_id": job.id,
                        "booking_id": booking.id,
                        "job_amount": job_amount,
                        "percentage": percentage,
                        "full_job_net": round(job_net, 2),
                        "leave_days": leave_days_in_job,
                        "total_job_days": len(job_dates),
                        "deducted_amount": round(deduction_for_job, 2),
                        "payable_amount": round(payable_for_job, 2),
                        "has_unpaid_leave": True,
                    }
                )
            else:
                # No leave, full payment
                gross_salary += job_net

                job_details_list.append(
                    {
                        "job_id": job.id,
                        "booking_id": booking.id,
                        "job_amount": job_amount,
                        "percentage": percentage,
                        "payable_amount": round(job_net, 2),
                        "has_unpaid_leave": False,
                    }
                )

        except Booking.DoesNotExist:
            continue

    net_salary = round(gross_salary, 2)
    deduction = round(total_deduction, 2)

    return net_salary, total_jobs, job_details_list, total_unpaid_leave_days, deduction


def calculate_payroll(
    employee: Union[Employee, ServiceProvider], start_date: date, bonus: float = None
):
    """
    Core payroll calculation.
    Returns salary data + job_details JSON for all employees.
    """
    payment_type = employee.payment_type
    bonus = bonus or 0.0
    job_details = {}

    if payment_type == EmployeePaymentType.MONTHLY.value:
        (
            net_salary,
            base_salary,
            total_days_in_month,
            unpaid_availed_leaves_count,
            deduction,
        ) = calculate_monthly_payroll(employee, start_date)
        labour_count = total_days_in_month
        job_details_list = {"leave_days": unpaid_availed_leaves_count}
        job_details = {"jobs": job_details_list}

    elif payment_type == EmployeePaymentType.PER_DAY.value:
        (
            net_salary,
            total_jobs,
            total_working_days,
            job_details_list,
            unpaid_availed_leaves_count,
            deduction,
        ) = calculate_daily_payroll(employee, start_date)
        labour_count = total_working_days
        job_details = {"jobs": job_details_list}

    elif payment_type == EmployeePaymentType.HOURLY.value:
        (
            net_salary,
            total_jobs,
            total_hours,
            job_details_list,
            unpaid_availed_leaves_count,
            deduction,
        ) = calculate_hourly_payroll(employee, start_date)
        labour_count = total_hours
        job_details = {"jobs": job_details_list}

    elif payment_type == EmployeePaymentType.PERCENTAGE_PER_JOB.value:
        (
            net_salary,
            total_jobs,
            job_details_list,
            unpaid_availed_leaves_count,
            deduction,
        ) = calculate_percentage_per_job_payroll(employee, start_date)
        base_salary = 0.0
        labour_count = total_jobs
        job_details = {"jobs": job_details_list}

    else:
        raise ValueError(f"Unknown payment type: {payment_type}")

    gross_salary = net_salary + bonus

    return {
        "bonus": bonus,
        "deduction": deduction,
        "gross_salary": gross_salary,
        "net_salary": net_salary,
        "unpaid_leaves": unpaid_availed_leaves_count,
        "labour_count": labour_count,
        "job_details": job_details,
    }


def create_or_update_payroll_stats(calculation_date, payroll_type):
    """
    Create or update PayrollStats for a given month and payroll type.
    Recalculates totals (paid, unpaid, payable) based on Payroll data.
    """
    logger = logging.getLogger(__name__)

    try:
        if payroll_type == PayrollType.Employee_Payroll.value:
            payrolls = Payroll.objects.filter(
                calculation_date=calculation_date,
                employee__serviceprovider__isnull=True,
            )
        else:
            payrolls = Payroll.objects.filter(
                calculation_date=calculation_date,
                employee__serviceprovider__isnull=False,
            )

        if not payrolls.exists():
            logger.warning(f"No payrolls found for {payroll_type} - {calculation_date}")
            return False

        no_of_records = payrolls.count()
        total_payable = sum((p.net_salary + p.bonus) for p in payrolls)

        paid_payrolls = payrolls.filter(status=PayrollStatus.PAID.value)
        total_paid = sum((p.net_salary + p.bonus) for p in paid_payrolls)

        total_unpaid = total_payable - total_paid

        stats, created = PayrollStats.objects.update_or_create(
            calculation_date=calculation_date,
            payroll_type=payroll_type,
            defaults={
                "no_of_records": no_of_records,
                "total_payable": total_payable,
                "total_paid": total_paid,
                "total_unpaid": total_unpaid,
            },
        )

        logger.info(
            f"PayrollStats {'created' if created else 'updated'} for {payroll_type} "
            f"({calculation_date}) | Records={no_of_records}, Paid={total_paid}, Unpaid={total_unpaid}, Payable={total_payable}"
        )

        return True

    except Exception as e:
        logger.error(f"Error creating/updating PayrollStats for {payroll_type}: {e}")
        return False
