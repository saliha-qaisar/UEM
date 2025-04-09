from django.db import models
from users.models import Timestamp, AssignedLeave
from django.core.validators import MinValueValidator
from users.enums import AvailedLeavesStatus, AVAILED_LEAVES_STATUS_CHOICES


class AvailedLeave(Timestamp):
    """
    Models for Availed Leave
    """

    assigned_leaves = models.ForeignKey(AssignedLeave, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    is_partially_availed = models.BooleanField(default=False)
    status = models.CharField(
        max_length=250,
        choices=AVAILED_LEAVES_STATUS_CHOICES,
        default=AvailedLeavesStatus.PENDING.value,
    )
    reason = models.TextField(null=True, blank=True)
    leaves_attachment = models.FileField(null=True, blank=True, upload_to="leaves/")
