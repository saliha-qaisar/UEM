import json
from datetime import datetime, timedelta

from django.forms import ValidationError

from users.enums import DeliveryWorkerSkill, UserTypes
from users.models.skill import Skill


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
