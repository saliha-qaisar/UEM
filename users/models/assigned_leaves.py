from django.db import models
from users.models import Timestamp, LeaveTypes
from django.core.validators import MinValueValidator
from users.enums import (
    LeavesPaymentType,
    LEAVES_PAYMENT_TYPE_CHOICES,
    LeavesTypesStatus,
    LEAVES_TYPE_STATUS_CHOICES,
)


class AssignedLeaves(Timestamp):
    """
    Leaves Assigned to specific employee and their remaining count
    """

    leave_type = models.ForeignKey(LeaveTypes, on_delete=models.CASCADE)
    remaining_count = models.FloatField()
    employee = models.ForeignKey("users.Employee", on_delete=models.CASCADE)
