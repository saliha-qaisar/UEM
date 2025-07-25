from rest_framework.exceptions import ValidationError

from jobs.enums.job_type import JobType
from jobs.models import SegregationType


def get_segregation_type_or_404(segregation_type_id):
    try:
        return SegregationType.objects.get(id=segregation_type_id, is_active=True)
    except SegregationType.DoesNotExist:
        raise Exception("No segregation type found.")


def validate_segregation_type_against_job(segregation, job):
    segregation_skills = set(segregation.skills.all())
    job_skills = set(job.segregation_type.skills.all())

    if segregation_skills & job_skills:

        if segregation.job_type == JobType.FIXED.value:
            employee_count = (
                job.segregation_type.no_of_employees
                if job.segregation_type.job_type == JobType.FIXED
                else job.no_of_employees
            )
            if int(segregation.no_of_employees) != int(employee_count):
                raise ValidationError(
                    {
                        "segregation": "The number of employees in the segregation does not match the number of employees in the job."
                    }
                )
            return True

        return True

    return False
