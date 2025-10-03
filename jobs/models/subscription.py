from datetime import date
from django.db import models
from django.core.validators import MinValueValidator
from django.forms import ValidationError


from users.models.timestamp import Timestamp
from users.models.client import Client

from jobs.models import Package
from jobs.enums import SubscriptionStatus, SUBSCRIPTION_STATUS_CHOICES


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
    ending_date = models.DateField(
        validators=[MinValueValidator(limit_value=date.today)]
    )
    status = models.CharField(
        max_length=100,
        choices=SUBSCRIPTION_STATUS_CHOICES,
        default=SubscriptionStatus.ACTIVE,
    )
    next_execution_date = models.DateField(
        validators=[MinValueValidator(limit_value=date.today)]
    )

    class Meta:
        unique_together = ("package", "client")

    def __str__(self):
        return (
            f"Subscription  Plan {self.plan.name} of client {self.client.first_name}."
        )

    @property
    def next_visit_date(self):
        """Get the next scheduled visit date"""
        from jobs.models import Job

        next_job = (
            Job.objects.filter(subscription=self, status="Pending Scheduling")
            .order_by("created_at")
            .first()
        )
        return next_job.created_at.date() if next_job else None

    def clean(self):
        if self.ending_date < (self.subscribing_date or date.today()):
            raise ValidationError("Ending date must be after subscribing date.")
        if self.ending_date < self.execution_date or self.execution_date < (
            self.subscribing_date or date.today()
        ):
            raise ValidationError(
                "Execution date must be between subscribing and ending date."
            )

        return super().clean()

    def get_all_jobs(self):
        """Get all jobs created for this subscription"""
        from jobs.models import Job

        return Job.objects.filter(subscription=self).order_by("created_at")

    def get_job_chain(self):
        """
        Get all jobs in chronological order following the prev_subscribed_job chain.
        Returns jobs from oldest to newest.
        """
        jobs = list(self.get_all_jobs())
        return jobs
