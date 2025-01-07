from django.db import models

from users.models import Employee, Timestamp


class Calendar(Timestamp):
    """
    Model to represent a workers calendar of one week.
    """

    employee_id = models.ForeignKey(
        Employee, on_delete=models.CASCADE, max_length=250, related_name="calendar"
    )
    year = models.PositiveSmallIntegerField(default=2025)
    month = models.PositiveSmallIntegerField(default=1)
    week = models.PositiveSmallIntegerField(default=1)

    def __str__(self):
        """
        String representation of the JobCategory object.
        """

        return self.employee_id.first_name
