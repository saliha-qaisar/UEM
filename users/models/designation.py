from django.db import models
from users.models.timestamp import Timestamp


class Designation(Timestamp):
    """
    Model representing a designation.
    """

    name = models.CharField(max_length=50)

    def __str__(self):
        """
        String representation of the Designation object.
        """
        return self.name
