from django.core.validators import MinValueValidator
from django.db import models

from users.enums import (
    LEAVES_PAYMENT_TYPE_CHOICES,
    LEAVES_TYPE_STATUS_CHOICES,
    LeavesPaymentType,
    LeavesTypesStatus,
)
from users.models.timestamp import Timestamp


class LeaveType(Timestamp):
    """
    Model representing configurable leavetypes.
    """

    type = models.CharField(max_length=250)
    count = models.FloatField(validators=[MinValueValidator(0.0)])
    payment = models.CharField(
        max_length=250,
        choices=LEAVES_PAYMENT_TYPE_CHOICES,
        default=LeavesPaymentType.UNPAID.value,
    )
    status = models.CharField(
        max_length=250,
        choices=LEAVES_TYPE_STATUS_CHOICES,
        default=LeavesTypesStatus.ACTIVE.value,
    )

    class Meta:
        unique_together = ("type", "count")
