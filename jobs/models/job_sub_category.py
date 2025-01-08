from django.db import models

from users.models import Timestamp
from jobs.models.job_category import JobCategory
from jobs.enums import JOB_SUB_TYPE_CHOICES, JobSubType
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator


def validate_duration(value):
    if value % 15 != 0:  # 15 minutes = 0.25 hours
        raise ValidationError("Duration must be a multiple of 15 minutes.")


class JobSubcategory(Timestamp):
    """
    Model to represent a Subcategory of job.
    """

    name = models.CharField(max_length=250)
    parent_categories = models.ManyToManyField(
        JobCategory, related_name="child_categories"
    )
    price = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    duration = models.FloatField(null=True, blank=True, validators=[validate_duration])
    sub_job_type = models.CharField(
        max_length=30, choices=JOB_SUB_TYPE_CHOICES, default=JobSubType.FIXED.value
    )
    no_of_employees = models.IntegerField(default=1, validators=[MinValueValidator(1)])

    def __str__(self):
        """
        String representation of the JobSubcategory object.
        """

        return self.name

    def clean(self):
        super().clean()
        if self.sub_job_type == JobSubType.FIXED.value and (
            self.duration is None or self.duration == 0.0
        ):
            raise ValidationError(
                {"duration": "For fixed jobs Duration must be greater than 0."}
            )
