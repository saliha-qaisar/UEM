from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.timezone import now, timedelta
from django.core.exceptions import ValidationError

from jobs.enums import (
    JOB_OCCURRENCE_TYPE_CHOICES,
    JOB_STATUS_CHOICES,
    JobOccurrenceType,
    JobType,
    EmployeeJobStatus,
    EMPLOYEE_JOB_STATUS_CHOICES,
    MediaType,
    JobCategoryType,
    JOB_CATEGORY_TYPE_CHOICES,
    REFUND_PAYMENT_STATUS_CHOICES,
    RefundPaymentStatus,
)
from users.models.timestamp import Timestamp
from .media import Media
from django.contrib.contenttypes.fields import GenericRelation


class JobEmployee(models.Model):
    """
    Through table for Job and Employee relationship.
    """

    job = models.ForeignKey("Job", on_delete=models.CASCADE)
    employee = models.ForeignKey("users.Employee", on_delete=models.CASCADE)
    count = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=30,
        choices=EMPLOYEE_JOB_STATUS_CHOICES,
        default=EmployeeJobStatus.PENDING_REQUEST.value,
    )
    cancellation_reason = models.TextField(null=True, blank=True)
    proof_of_arrival = GenericRelation(Media, related_query_name="jobemployee")
    expiry_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(null=True, blank=True)
    latitude = models.FloatField(default=0.0)
    longitude = models.FloatField(default=0.0)
    is_tracked = models.BooleanField(default=False)

    class Meta:
        unique_together = ("job", "employee")
        ordering = ["-is_tracked"]

    def __str__(self):
        return f"{self.employee} assigned to {self.job} - Status: {self.status}"

    def save(self, *args, **kwargs):
        if not self.pk:
            self.expiry_at = now() + timedelta(minutes=40)
        return super().save(*args, **kwargs)


class Job(Timestamp):
    """
    Model representing a Job.
    """

    client = models.ForeignKey(
        "users.Client", on_delete=models.SET_NULL, null=True, blank=True
    )

    employees = models.ManyToManyField(
        "users.Employee", through="JobEmployee", related_name="jobs"
    )

    subscription = models.ForeignKey(
        "Subscription",
        on_delete=models.SET_NULL,
        null=True,
        related_name="jobs",
        blank=True,
    )

    schedule_medium = models.CharField(
        max_length=30,
        choices=JOB_OCCURRENCE_TYPE_CHOICES,
        default=JobOccurrenceType.ONE_TIME.value,
    )

    status = models.CharField(
        max_length=30, choices=JOB_STATUS_CHOICES, default="Pending Scheduling"
    )
    refund_status = models.CharField(
        max_length=40,
        choices=REFUND_PAYMENT_STATUS_CHOICES,
        default=RefundPaymentStatus.NOT_REQUESTED.value,
    )
    status_updated_at = models.DateTimeField(null=True, blank=True)

    segregation_type = models.ForeignKey(
        "SegregationType", on_delete=models.SET_NULL, null=True, related_name="Jobs"
    )

    no_of_hours = models.IntegerField(
        null=True, blank=True, validators=[MinValueValidator(0)]
    )

    no_of_employees = models.IntegerField(
        default=0, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    address = models.CharField(max_length=256)
    latitude = models.FloatField(default=0.0)
    longitude = models.FloatField(default=0.0)
    price = models.FloatField()
    detailed_address = models.TextField(null=True, blank=True)
    additional_notes = models.TextField(null=True, blank=True)

    prev_subscribed_job = models.OneToOneField(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_subscribed_job",
    )

    add_on_service_job = models.OneToOneField(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="jobs",
    )

    job_category_type = models.CharField(
        max_length=30,
        choices=JOB_CATEGORY_TYPE_CHOICES,
        default=JobCategoryType.SERVICE.value,
    )
    cancellation_reason = models.TextField(null=True, blank=True)
    rating = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(5.0)],
        default=0.0,
    )
    feedback = models.TextField(null=True, blank=True)

    additional_adds_on_hours = models.IntegerField(
        null=True, blank=True, validators=[MinValueValidator(0)]
    )

    client_feedback_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="media_client_feedback",
        related_name="media_client_feedback",
        limit_choices_to={"media_type": MediaType.CLIENT_FEEDBACK},
    )

    client_attachment_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="client_attachment_media",
        related_name="client_attachment_media",
        limit_choices_to={"media_type": MediaType.CLIENT_ATTACHMENT},
    )

    worker_before_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="worker_before_media",
        related_name="worker_before_media",
        limit_choices_to={"media_type": MediaType.WORKER_BEFORE_JOB},
    )

    worker_after_media = GenericRelation(
        Media,
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="worker_after_media",
        related_name="worker_after_media",
        limit_choices_to={"media_type": MediaType.WORKER_AFTER_JOB},
    )

    def clean(self):
        """
        Ensure that the parent_job is not the current job itself or its parent.
        """
        if not self.client and not self.subscription:
            raise ValidationError(
                "Client or Subscription is required for jobs. "
                "Set Client for ONE TIME job and Subscription for RECURRING job."
            )
        # if self.client and self.subscription:
        #     raise ValidationError(
        #         "Set Client for ONE TIME job and Subscription for RECURRING job. "
        #         "Client and Subscription cannot be set together."
        #     )
        if (
            self.subscription
            and self.schedule_medium == JobOccurrenceType.ONE_TIME.value
        ):
            raise ValidationError("Job Type for subscription job should be recurring.")

        if (self.schedule_medium == JobOccurrenceType.RECURRING.value) and (
            not self.subscription
        ):
            raise ValidationError("subscription is required for recurring jobs")
        if (self.schedule_medium == JobOccurrenceType.ONE_TIME.value) and (
            not self.client
        ):
            raise ValidationError("Client is required for One Time jobs")

        if self.prev_subscribed_job and self.prev_subscribed_job == self:
            raise ValidationError("A job cannot be subsequent recurrence job of itself")

        if (
            self.prev_subscribed_job
            and self.prev_subscribed_job.prev_subscribed_job
            and self.prev_subscribed_job.prev_subscribed_job == self
        ):
            raise ValidationError(
                "A recurring job cannot be subsequent parent recurring job of its parent."
            )

        if self.add_on_service_job and self.add_on_service_job == self:
            raise ValidationError("A job cannot be add _on of itself")

        if (
            self.add_on_service_job
            and self.add_on_service_job.add_on_service_job
            and self.add_on_service_job.add_on_service_job == self
        ):
            raise ValidationError("A job cannot be parent job of its parent.")
        if (
            self.prev_subscribed_job
            and self.prev_subscribed_job.subscription != self.subscription
        ):
            raise ValidationError(
                "A job cannot be parent job of some other subscription job or ONE TIME Job."
            )
        if self.segregation_type.job_type == JobType.HOURLY.value and (
            self.no_of_hours is None or self.no_of_employees < 1
        ):
            raise ValidationError(
                "An hourly job must have a valid number of hours and at least one employee."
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

        job_category_type = (
            self.segregation_type.name
            if self.segregation_type
            else "Unknown Job Subcategory"
        )

        return f"Job {self.id} for {client_name}  ({job_category_type}) - Status: {self.status} - type {self.job_category_type}. "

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
