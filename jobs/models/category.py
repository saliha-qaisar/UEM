from django.db import models
from django.forms import ValidationError
from django.core.validators import MinValueValidator

from jobs.models import SegregationType, CategoryType
from jobs.enums import JobType, JOB_TYPE_CHOICES
from users.models import Timestamp, Skill


class Category(Timestamp):
    """
    Model to represent booking of a job
    """

    name = models.CharField(max_length=250, unique=True)
    description = models.TextField(null=True, blank=True)
    segregation_type = models.ForeignKey(
        SegregationType, on_delete=models.SET_NULL, null=True, blank=True
    )
    category_type = models.ForeignKey(CategoryType, on_delete=models.CASCADE, null=True)

    parent_category = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    number_of_hours = models.IntegerField(
        null=True, blank=True, validators=[MinValueValidator(0)], default=0
    )
    job_type = models.CharField(
        max_length=30,
        choices=JOB_TYPE_CHOICES,
        null=True,
        blank=True,
    )
    discount = models.ForeignKey(
        "Discount", on_delete=models.SET_NULL, null=True, blank=True
    )
    no_of_employees = models.IntegerField(default=1, validators=[MinValueValidator(1)])
    is_active = models.BooleanField(default=True)
    price_per_unit = models.ManyToManyField(
        "CategoryUnitPrice", related_name="Category", blank=True
    )
    skills = models.ManyToManyField(Skill, related_name="Category", blank=True)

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

        if self.parent_category and self.parent_category == self:
            raise ValidationError("A job category cannot be parent of itself")

        if (
            self.parent_category
            and self.parent_category.parent_category
            and self.parent_category.parent_category == self
        ):
            raise ValidationError(
                "A job category cannot be parent Category  of its parent."
            )
        if (
            self.parent_category
            and self.parent_category.category_type == self.category_type
        ):
            raise ValidationError(
                "A job category cannot have  parent of same herichical level."
            )

        if self.category_type in CategoryType.get_all_last_nodes():
            if self.parent_category is None:
                raise ValidationError("Parent Category is required.")
            if self.job_type == JobType.FIXED.value and (
                self.number_of_hours is None or self.number_of_hours == 0
            ):
                raise ValidationError(
                    {
                        "number_of_hours": "For fixed jobs Number of hours must be greater than 0."
                    }
                )

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
