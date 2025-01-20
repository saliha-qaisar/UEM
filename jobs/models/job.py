from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError

from jobs.enums import (
    JOB_OCCURANCE_TYPE_CHOICES,
    JOB_STATUS_CHOICES,
    JobOccuranceType,
    JobType,
)
from jobs.models import JobCategory, JobSubcategory
from users.models import Client, Employee, Timestamp


class Job(Timestamp):
    """
    Model representing a Job.
    """

    client = models.ForeignKey(Client, on_delete=models.SET_NULL, null=True, blank=True)
    employees = models.ManyToManyField(Employee, related_name="employees", blank=True)
    subscription = models.ForeignKey(
        "Subscription",
        on_delete=models.SET_NULL,
        null=True,
        related_name="jobs",
        blank=True,
    )
    schedule_medium = models.CharField(
        max_length=30,
        choices=JOB_OCCURANCE_TYPE_CHOICES,
        default=JobOccuranceType.ONE_TIME.value,
    )
    status = models.CharField(
        max_length=30, choices=JOB_STATUS_CHOICES, default="Pending Scheduling"
    )
    status_updated_at = models.DateTimeField(null=True, blank=True)
    job_category = models.ForeignKey(JobCategory, on_delete=models.SET_NULL, null=True)
    job_subcategory = models.ForeignKey(
        JobSubcategory, on_delete=models.SET_NULL, null=True
    )
    additional_notes = models.TextField(null=True, blank=True)
    prev_subscribed_job = models.OneToOneField(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_subscribed_job",
    )
    prev_job = models.OneToOneField(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_job",
    )
    cancellation_reason = models.TextField(null=True, blank=True)
    proof_of_arrival = models.FileField(
        upload_to="proof_of_arrival/", null=True, blank=True
    )
    proof_of_completion = models.FileField(
        upload_to="proof_of_completion/", null=True, blank=True
    )
    rating = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(5.0)],
        default=0.0,
    )
    feedback = models.TextField(null=True, blank=True)

    def clean(self):
        """
        Ensure that the parent_job is not the current job itself or its parent.
        """
        print("Client and SUbscriptiopn", self.client, self.subscription)

        if not self.client and not self.subscription:
            raise ValidationError(
                "Client or Subscription is required for jobs. "
                "Set Client for ONE TIME job and Subscription for RECURRING job."
            )
        if self.client and self.subscription:
            raise ValidationError(
                "Set Client for ONE TIME job and Subscription for RECURRING job. "
                "Client and Subscription cannot be set togather."
            )
        if (
            self.subscription
            and self.schedule_medium == JobOccuranceType.ONE_TIME.value
        ):
            raise ValidationError("Job Type for subscription job should be recurring.")

        if (self.schedule_medium == JobOccuranceType.RECURRING.value) and (
            not self.subscription
        ):
            raise ValidationError("subscription is required for recurring jobs")
        if (self.schedule_medium == JobOccuranceType.ONE_TIME.value) and (
            not self.client
        ):
            raise ValidationError("Client is required for One Time jobs")

        if self.prev_subscribed_job and self.prev_subscribed_job == self:
            raise ValidationError("A job cannot be subsequent reccurence job of itself")

        if (
            self.prev_subscribed_job
            and self.prev_subscribed_job.prev_subscribed_job
            and self.prev_subscribed_job.prev_subscribed_job == self
        ):
            raise ValidationError(
                "A recurring job cannot be subsequent parent recurring job of its parent."
            )

        if self.prev_job and self.prev_job == self:
            raise ValidationError("A job cannot be parent of itself")

        if self.prev_job and self.prev_job.prev_job and self.prev_job.prev_job == self:
            raise ValidationError("A job cannot be parent job of its parent.")
        if (
            self.prev_subscribed_job
            and self.prev_subscribed_job.subscription != self.subscription
        ):
            raise ValidationError(
                "A job cannot be parent job of some other subscription job or ONE TIME Job."
            )

        if self.job_subcategory:
            if not self.job_category:
                raise ValidationError(
                    "A category must be selected if a subcategory is chosen."
                )
            elif not self.job_subcategory.parent_categories.filter(
                id=self.job_category.id
            ).exists():
                raise ValidationError(
                    "Subcategory must belong to the selected category."
                )

        super().clean()

    def save(self, *args, **kwargs):
        """
        Override the save method to run full_clean before saving.
        """
        if self.pk:
            previous_instance = Job.objects.get(pk=self.pk)
            if previous_instance.status != self.status:
                self.status_updated_at = now()
        else:
            self.status_updated_at = now()

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        """
        String representation of the job object.
        """
        client_name = (
            f"{self.client.first_name} {self.client.last_name}"
            if self.client
            else "Unknown Client"
        )
        job_category = (
            self.job_category.name if self.job_category else "Unknown Job Category"
        )
        job_subcategory = (
            self.job_subcategory.name
            if self.job_subcategory
            else "Unknown Job Subcategory"
        )

        return f"Job for {client_name} ({job_category}) ({job_subcategory}) - Status: {self.status}"

    def get_parent_chain(self):
        """
        Get all parent jobs in the chain starting from this job.
        """
        chain = []
        current_job = self

        while current_job.prev_job is not None:
            chain.append(current_job.prev_job)
            current_job = current_job.prev_job

        return chain

    def get_subscription_chain(self):
        """
        Get all  jobs of one subscription in the chain starting from this job.
        """
        chain = []
        current_job = self

        while current_job.prev_subscribed_job is not None:
            chain.append(current_job.prev_subscribed_job)
            current_job = current_job.prev_subscribed_job

        return chain
