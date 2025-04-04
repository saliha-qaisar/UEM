from django.db import models
from users.models import Timestamp
from django.core.validators import MinValueValidator
from users.enums import (
    LeavesPaymentType,
    LEAVES_PAYMENT_TYPE_CHOICES,
    LeavesTypesStatus,
    LEAVES_TYPE_STATUS_CHOICES,
)


class LeaveTypes(Timestamp):
    """
    Model representing configurable leavetypes.
    """

    type = models.CharField(max_length=250, null=True, blank=True)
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
