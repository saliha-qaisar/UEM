from datetime import datetime, timedelta
import json

from django.forms import ValidationError

from users.enums import UserTypes, DeliveryWorkerSkill
from users.models.skill import Skill


def validate_employee_request(request):
    if request.get("skills", []) == []:
        raise ValidationError("Please select atleast one skill.")
    else:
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

    if request.get("effective_date", None) == None:
        raise ValidationError("Effective date is required.")
    effective_date = request["effective_date"]

    if request.get("shifts", []) == []:
        raise ValidationError("Please Add at least one shift.")
    else:
        shifts = json.loads(request["shifts"])
        try:
            from jobs.utils import check_overlap_shifts

            check_overlap_shifts(shifts)

        except ValidationError as e:
            raise e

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
    from users.models import Employee
    from jobs.utils import get_shift_for_employee_on_date, get_job_hours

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
