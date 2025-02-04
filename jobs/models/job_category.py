from django.db import models

from users.models import Timestamp
from users.models import Skill


class JobCategory(Timestamp):
    """
    Model to represent a Category of Job.
    """

    name = models.CharField(max_length=250)
    skills = models.ManyToManyField(Skill, related_name="JobCategory")

    def __str__(self):
        """
        String representation of the JobCategory object.
        """

        return self.name
