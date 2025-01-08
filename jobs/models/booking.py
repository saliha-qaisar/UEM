from django.db import models
from users.models import Employee, Timestamp

from .job import Job


class Booking(Timestamp):
    """
    Model to represent booking of a job
    """

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="slots")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    start_time = models.TimeField()
    end_time = models.TimeField()
    date = models.DateField()

    def __str__(self):
        return f"{self.job} - {self.date} {self.start_time} - {self.end_time}"
