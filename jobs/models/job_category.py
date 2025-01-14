from django.db import models

from users.models import Timestamp


class JobCategory(Timestamp):
    """
    Model to represent a Category of Job.
    """

    name = models.CharField(max_length=250)

    def __str__(self):
        """
        String representation of the JobCategory object.
        """

        return self.name
