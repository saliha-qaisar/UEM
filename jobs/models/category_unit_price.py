from django.db import models

from django.core.validators import MinValueValidator
from users.models import Timestamp


class CategoryUnitPrice(Timestamp):
    """
    Model to store price per unit for different quantities
    """

    title_of_unit = models.CharField(max_length=100)
    unit = models.IntegerField(validators=[MinValueValidator(1)], default=1)
    price = models.FloatField(validators=[MinValueValidator(0.0)])

    class Meta:
        unique_together = ("unit", "price", "title_of_unit")

    def __str__(self):
        return f"{self.unit} units - ${self.price}"
