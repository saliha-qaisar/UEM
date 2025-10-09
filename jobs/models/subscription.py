from datetime import date
from django.db import models
from django.core.validators import MinValueValidator
from django.forms import ValidationError


from users.models.timestamp import Timestamp
from users.models.client import Client

from jobs.models import Package
from jobs.enums import SubscriptionStatus, SUBSCRIPTION_STATUS_CHOICES


def validate_not_past(value):
    if value < date.today():
        raise ValidationError("Date cannot be in the past.")


class Subscription(Timestamp):
    """
    Model to represent  SUbscription

    """

    package = models.ForeignKey(
        Package, on_delete=models.CASCADE, related_name="subscription"
    )
    client = models.ForeignKey(
        Client, on_delete=models.CASCADE, related_name="subscription"
    )

    start_date = models.DateField(auto_now_add=True)
    ending_date = models.DateField(validators=[validate_not_past])
    status = models.CharField(
        max_length=100,
        choices=SUBSCRIPTION_STATUS_CHOICES,
        default=SubscriptionStatus.PENDING,
    )
    execution_date = models.DateField(validators=[validate_not_past])
    preferred_start_time = models.TimeField(default="00:00")
    # prefered_end_time=models.TimeField(default="00:00")

    address = models.ForeignKey("users.Address", on_delete=models.SET_NULL, null=True)
    detailed_address = models.TextField(null=True, blank=True)

    ### The next visit date initially it will contain date of first visit.
    next_visit_schedule = models.DateField(
        null=True, blank=True, validators=[validate_not_past]
    )
    ### In case of BI-WEEKLY
    second_execution_date = models.DateField(
        null=True, blank=True, validators=[validate_not_past]
    )
    visit_dates = models.JSONField(null=True, blank=True)
    parent_subscription = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="renewed_subscriptions",
        help_text="The previous subscription this one was renewed from.",
    )
    renewed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["client", "package"],
                condition=(
                    models.Q(ending_date__gte=date.today()) & models.Q(status="ACTIVE")
                ),
                name="unique_active_subscription_per_client_package",
            )
        ]

    def __str__(self):
        return (
            f"Subscription Plan {self.package.name} of client {self.client.first_name}."
        )

    @property
    def next_visit_date(self):
        """Get the next scheduled visit date from jobs"""
        from jobs.models import Job

        next_job = (
            Job.objects.filter(subscription=self, status="Pending Scheduling")
            .order_by("created_at")
            .first()
        )
        return next_job.created_at.date() if next_job else None

    def clean(self):
        today = date.today()

        if self.ending_date < (self.start_date or today):
            raise ValidationError("Ending date must be after subscription start date.")

        if self.execution_date < (self.start_date or today):
            raise ValidationError(
                "Execution date must be after subscription start date."
            )

        if self.execution_date > self.ending_date:
            raise ValidationError("Execution date must not exceed ending date.")

        if self.next_visit_schedule:
            if self.next_visit_schedule <= self.execution_date:
                raise ValidationError(
                    "Next visit schedule must be after the execution date."
                )

        return super().clean()

    def get_all_jobs(self):
        """Get all jobs created for this subscription"""
        from jobs.models import Job

        return Job.objects.filter(subscription=self).order_by("created_at")

    def get_job_chain(self):
        """
        Get all jobs in chronological order.
        Returns jobs from oldest to newest.
        """
        return list(self.get_all_jobs())
