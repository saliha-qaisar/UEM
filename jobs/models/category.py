from django.db import models
from django.forms import ValidationError
from django.core.validators import MinValueValidator

from jobs.models import SegregationType, CategoryType
from jobs.enums import JobType, JOB_TYPE_CHOICES
from users.models import Timestamp, Skill


def validate_duration(value):
    if value % 15 != 0:  # 15 minutes = 0.25 hours
        raise ValidationError("Duration must be a multiple of 15 minutes.")


class Category(Timestamp):
    """
    Model to represent booking of a job
    """

    name = models.CharField(max_length=250, unique=True)
    description = models.TextField(null=True, blank=True)
    segregation_type = models.ForeignKey(
        SegregationType, on_delete=models.SET_NULL, null=True, blank=True
    )
    category_type = models.ForeignKey(
        CategoryType, on_delete=models.SET_NULL, null=True
    )
    skills = models.ManyToManyField(Skill, related_name="Category", blank=True)

    parent_category = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    duration = models.FloatField(null=True, blank=True, validators=[validate_duration])
    job_type = models.CharField(
        max_length=30,
        choices=JOB_TYPE_CHOICES,
        default=JobType.FIXED.value,
        null=True,
        blank=True,
    )
    discount = models.ForeignKey(
        "Discount", on_delete=models.SET_NULL, null=True, blank=True
    )
    no_of_employees = models.IntegerField(default=1, validators=[MinValueValidator(1)])
    is_active = models.BooleanField(default=True)
    price_per_unit = models.ManyToManyField(
        "CategoryUnitPrice", related_name="price_per_units", blank=True
    )

    def __str__(self):
        """
        String representation of the JobSubcategory object.
        """

        return f"{self.name} - {self.category_type.name}"

    class Meta:
        verbose_name = "Categories"
        verbose_name_plural = " Categories"

    def clean(self):
        super().clean()

        if self.job_type == JobType.FIXED.value and (
            self.duration is None or self.duration == 0.0
        ):
            raise ValidationError(
                {"duration": "For fixed jobs Duration must be greater than 0."}
            )
        # last_node=CategoryType.get_all_last_nodes()
        # if self.category_type  in last_node:
        #     if not self.price_per_unit.all().exists():
        #         raise ValidationError(
        #             {"price_per_unit": "Price per unit is required for last node of job categories."}
        #         )
        #     if not self.skill.all().exists():
        #         raise ValidationError(
        #             {"skills": "Skills are required for last node of job categories."}
        #         )

        return super().clean()

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        last_nodes = CategoryType.get_all_last_nodes()

        if self.category_type in last_nodes:
            if (
                not self.price_per_unit.all().exists()
            ):  # Use .all().exists() for ManyToManyField
                raise ValidationError(
                    {
                        "price_per_unit": "Minimimum Price for one unit is required for the last node of job categories."
                    }
                )

            # Check if skills is empty
            if (
                not self.skills.all().exists()
            ):  # Use .all().exists() for ManyToManyField
                raise ValidationError(
                    {
                        "skills": "Skills are required for the last node of job categories."
                    }
                )

        # Call the superclass save method again to ensure everything is saved
        super().save(*args, **kwargs)
