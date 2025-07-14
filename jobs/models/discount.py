from datetime import date

from django.core.validators import MinValueValidator
from django.db import models

from users.models.timestamp import Timestamp


class Discount(Timestamp):
    """
    Model to represent a Discount offered by coupon code.
    """

    coupon_code = models.CharField(max_length=250, unique=True)
    amount_percent = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    start_date = models.DateField(default=date.today)
    end_date = models.DateField(default=date.today)

    def __str__(self):
        """
        Returns the string representation of the Discount object, which is the coupon code.
        """
        return f"{self.coupon_code} - {self.amount_percent}%"
