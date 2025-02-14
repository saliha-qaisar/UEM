from jobs.enums.job_status import JobStatus
from jobs.models import Job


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
