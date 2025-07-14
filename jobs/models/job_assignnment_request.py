from django.db import models

from jobs.enums import JOB_ASSIGNMENT_STATUS_CHOICES, JobAssignmentStatus
from jobs.models import Job


class JobAssignmentRequest(models.Model):
    """
    Model to track job assignment requests sent to employees.
    """

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Accepted", "Accepted"),
        ("Rejected", "Rejected"),
    ]

    job = models.ForeignKey(
        "Job", on_delete=models.CASCADE, related_name="assignment_requests"
    )
    employee = models.ForeignKey(
        "users.Employee", on_delete=models.CASCADE, related_name="job_requests"
    )
    status = models.CharField(
        max_length=100,
        choices=JOB_ASSIGNMENT_STATUS_CHOICES,
        default=JobAssignmentStatus.PENDING,
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(null=True, blank=True)

    class Meta:
        unique_together = ("job", "employee")
