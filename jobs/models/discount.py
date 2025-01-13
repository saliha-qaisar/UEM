from django.db import models
from django.core.validators import MinValueValidator
from datetime import date

from users.models import Timestamp


class Discount(Timestamp):
    """
    Model to represent a Discount offered by coupon code.
    """

    coupon_code = models.CharField(max_length=250, unique=True)
    amount_percent = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    start_date = models.DateField(default=date.today)
    end_date = models.DateField(default=date.today)
    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="discount",
    )

    def __str__(self):
        """
        Returns the string representation of the Discount object, which is the coupon code.
        """
        return f"{self.coupon_code} - {self.amount_percent}%"
