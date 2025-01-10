from django.db import models
from users.models import Timestamp


class Region(Timestamp):
    """
    Model to represent Types of Region.
    """

    country = models.CharField(max_length=250)
    area = models.CharField(max_length=250)
    city = models.CharField(max_length=250)

    def __str__(self):
        """
        String representation of the Region object.
        """
        return f"{self.country} - {self.city} - {self.area}"
