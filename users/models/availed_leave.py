from datetime import date
from django.db import models
from django.forms import ValidationError


from users.models.timestamp import Timestamp
from users.models.assigned_leave import AssignedLeave
from users.enums import AvailedLeavesStatus, AVAILED_LEAVES_STATUS_CHOICES
from django.contrib.contenttypes.fields import GenericRelation
from jobs.models import Media


class AvailedLeave(Timestamp):
    """
    Models for Availed Leave
    """

    assigned_leave = models.ForeignKey(
        AssignedLeave, on_delete=models.CASCADE, related_name="availed_leaves"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    is_partially_availed = models.BooleanField(default=False)
    status = models.CharField(
        max_length=250,
        choices=AVAILED_LEAVES_STATUS_CHOICES,
        default=AvailedLeavesStatus.PENDING.value,
    )
    reason = models.TextField(null=True, blank=True)
    approved_by = models.ForeignKey(
        "users.Coordinator", on_delete=models.SET_NULL, null=True, blank=True
    )
    GenericRelation("jobs.Media", related_query_name="availed_leaves")

    def clean(self):
        if self.start_date < date.today() or self.end_date < date.today():
            raise ValidationError("Cannot apply leave in past")

        if self.start_date > self.end_date:
            raise ValidationError("Start date should be less than end date")
        if self.start_date.year != self.assigned_leave.year:
            raise ValidationError("Leave must be within the assigned year")

        return super().clean()

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def formatted_dates(self) -> str:
        """Return leave dates in single-day or range format."""
        if self.start_date == self.end_date:
            return self.start_date.strftime("%Y-%m-%d")
        return f"{self.start_date.strftime('%Y-%m-%d')} - {self.end_date.strftime('%Y-%m-%d')}"
