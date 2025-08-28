from django.db import models
from users.models.timestamp import Timestamp
from users.models.leave_type import LeaveType
from django.core.validators import MinValueValidator
from users.enums import (
    LeavesPaymentType,
    LEAVES_PAYMENT_TYPE_CHOICES,
    LeavesTypesStatus,
    LEAVES_TYPE_STATUS_CHOICES,
)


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
    year = models.PositiveIntegerField()

    class Meta:
        unique_together = ("leave_type", "employee", "year")

    def __str__(self):
        return f"{self.leave_type.type} - {self.year}"
