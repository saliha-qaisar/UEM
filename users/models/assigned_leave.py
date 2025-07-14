from django.core.validators import MinValueValidator
from django.db import models

from users.enums import (
    LEAVES_PAYMENT_TYPE_CHOICES,
    LEAVES_TYPE_STATUS_CHOICES,
    LeavesPaymentType,
    LeavesTypesStatus,
)
from users.models.leave_type import LeaveType
from users.models.timestamp import Timestamp


class AssignedLeave(Timestamp):
    """
    Leaves Assigned to specific employee and their remaining count
    """

    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.CASCADE, related_name="assigned_leaves"
    )
    utilized_count = models.FloatField(default=0)
    employee = models.ForeignKey(
        "users.Employee", on_delete=models.CASCADE, related_name="assigned_leaves"
    )

    class Meta:
        unique_together = ("leave_type", "employee")
