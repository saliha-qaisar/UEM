from django.db import models
from users.models import Timestamp
from .job_sub_category import JobSubcategory
from .package import Package


class Service(Timestamp):
    """
    Model to represent services provided by certain package
    """

    job_sub_category = models.ForeignKey(
        JobSubcategory, on_delete=models.CASCADE, related_name="services"
    )
    count = models.IntegerField(default=0)
    package = models.ManyToManyField(Package, related_name="services")

    def is_infinity(self):
        return self.count == -1  # -1 represents infinity

    def __str__(self):
        return f"{self.job_sub_category.name}  is offered   {self.count} time in"
