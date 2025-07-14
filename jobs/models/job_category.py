from django.db import models

from users.models.skill import Skill
from users.models.timestamp import Timestamp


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
