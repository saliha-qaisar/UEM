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


def get_segregation_types_against_category(
    obj, user, common_skills=None, employee_count=None, is_active=False
):
    """
    This function is related to  { segregation_types = serializers.SerializerMethodField()}
    It fetches all seggregations for a category and append it to that category in attachments field.
    segregation_types don't exist on Model Level.

    """
    from jobs.serializers.seggregationn_type_serializer import SegregationTypeSerializer
    from django.contrib.auth.models import AnonymousUser
    from users.enums import UserTypes
    from django.db.models import Q

    segregation_types = SegregationType.objects.filter(category=obj)
    if (
        is_active
        or not user
        or isinstance(user, AnonymousUser)
        or not hasattr(user, UserTypes.COORDINATOR)
    ):
        segregation_types = segregation_types.filter(is_active=True)
    if common_skills is not None:

        segregation_types = segregation_types.filter(
            skills__id__in=common_skills, is_active=True
        ).distinct()
        job_type_filter = Q(job_type=JobType.HOURLY.value)
        if employee_count is not None:
            job_type_filter |= Q(
                job_type=JobType.FIXED.value, no_of_employees=int(employee_count)
            )
        else:
            job_type_filter |= Q(job_type=JobType.FIXED.value)
        segregation_types = segregation_types.filter(job_type_filter)

    return segregation_types
