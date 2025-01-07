from django.db import models

from users.models import Timestamp
from jobs.models.job_category import JobCategory
from jobs.enums import JOB_SUB_TYPE_CHOICES, JobSubType


class JobSubcategory(Timestamp):
    """
    Model to represent a Subcategory of job.
    """

    name = models.CharField(max_length=250)
    parent_categories = models.ManyToManyField(
        JobCategory, related_name="child_categories"
    )
    price = models.FloatField(null=True, blank=True)
    duration = models.FloatField(null=True, blank=True)
    sub_job_type = models.CharField(
        max_length=30, choices=JOB_SUB_TYPE_CHOICES, default=JobSubType.FIXED.value
    )
    no_of_employees = models.IntegerField(default=1)

    def __str__(self):
        """
        String representation of the JobSubcategory object.
        """

        return self.name
