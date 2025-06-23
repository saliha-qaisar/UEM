from django.db import models, IntegrityError

from users.models.timestamp import Timestamp
from users.models.skill import Skill
from django.core.validators import MinValueValidator
from jobs.enums import JobType, JOB_TYPE_CHOICES
from django.forms import ValidationError


class SegregationType(Timestamp):
    """
    Model to represent a Segregation Type.
    Title: To represent like this segregation is  By type (Apartment or Villa) By Package
    This Model represents type of category like Kitchen clog removal of type fixed.
    """

    title = models.CharField(max_length=250, null=True, blank=True)
    name = models.CharField(max_length=250)
    no_of_hours = models.IntegerField(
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
    no_of_employees = models.IntegerField(default=0, validators=[MinValueValidator(0)])

    price_per_unit = models.ManyToManyField(
        "CategoryUnitPrice",
        related_name="Category",
    )
    skills = models.ManyToManyField(Skill, related_name="Seggregation")
    category = models.ForeignKey(
        "Category",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="SegregationType",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("name", "category", "job_type")

    def __str__(self):
        """
        String representation of the Segregation Type object.
        """
        return f"{self.name} of {self.category.name}"

    def clean(self):
        if self.job_type == JobType.FIXED.value:
            if self.no_of_hours is None or self.no_of_hours == 0:
                raise ValidationError(
                    {
                        "no_of_hours": "For fixed jobs Number of hours must be greater than 0."
                    }
                )
            if self.no_of_employees == 0:
                raise ValidationError(
                    {
                        "no_of_employees": "For fixed jobs Number of employees must be greater than 0."
                    }
                )

        return super().clean()

    def save(self, *args, **kwargs):
        try:
            super().save(*args, **kwargs)
        except (Exception, ValidationError, IntegrityError) as e:

            message = str(e)

            if "non_field-errors" in message:
                raise ValidationError(
                    {
                        "name": "This name already exists under the selected parent category with same job type."
                    }
                )

            else:
                raise

    def is_only_in_hierarchy(self):
        """
        Check if this category is the only one at its level:
        - If it has a parent, check if it's the only child of that parent.
        - If it has no parent, check if it's the only top-level category.
        """
        from jobs.models.category import Category

        if self.category:
            return (
                not Category.objects.filter(id=self.category.id)
                .exclude(pk=self.pk)
                .exists()
            )
        else:
            return (
                not Category.objects.filter(parent_category__isnull=True)
                .exclude(pk=self.pk)
                .exists()
            )
