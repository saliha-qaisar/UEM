from django.db import models

from users.models import Timestamp
from jobs.models import CategoryType


class SegregationType(Timestamp):
    """
    Model to represent a Segregation Type.
    Title: To represent like this segregation is  By type (Apartment or Villa) By Backage
    """

    title = models.CharField(max_length=250, null=True, blank=True)
    name = models.CharField(max_length=250)
    # To bind the segregation type with a category Type for example , apartment or villa type is bound to sub-category type
    category_type = models.ForeignKey(
        CategoryType, on_delete=models.SET_NULL, null=True
    )

    class Meta:
        unique_together = ("name", "category_type")

    def __str__(self):
        """
        String representation of the Segregation Type object.
        """
        return self.name
