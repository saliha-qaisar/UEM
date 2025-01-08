from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.forms import ValidationError
from users.models import Employee, Timestamp
from .job_sub_category import JobSubcategory


class Slot(Timestamp):
    """
    Model to represent time slots for a specific sub-category, including employees assigned to the slot.
    """

    sub_category = models.ForeignKey(
        "JobSubCategory", on_delete=models.CASCADE, related_name="slots"
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    date = models.DateField()
    employees = models.ManyToManyField(Employee, related_name="slots", blank=True)

    def __str__(self):
        return f"{self.sub_category} - {self.date} {self.start_time} - {self.end_time}"
