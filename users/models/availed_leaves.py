from django.db import models
from users.models import Timestamp, AssignedLeaves
from django.core.validators import MinValueValidator
from users.enums import AvailedLeavesStatus, AVAILED_LEAVES_STATUS_CHOICES


class AvailedLeaves(Timestamp):
    """
    Models for Availed Leaves
    """

    assigned_leaves = models.ForeignKey(AssignedLeaves, on_delete=models.CASCADE)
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
