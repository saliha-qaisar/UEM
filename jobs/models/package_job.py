from django.db import models

from users.models.timestamp import Timestamp

from .job_sub_category import JobSubcategory
from .package import Package


class PackageJob(Timestamp):
    """
    Model to represent a job offered by a package
    """

    job_sub_category = models.ForeignKey(
        JobSubcategory, on_delete=models.CASCADE, related_name="package_job"
    )
    count = models.IntegerField(default=0)
    package = models.ForeignKey(
        Package, on_delete=models.CASCADE, related_name="package_job"
    )

    def is_infinity(self):
        return self.count == -1  # -1 represents infinity

    def __str__(self):
        return f"{self.job_sub_category.name}  is offered   {self.count} time in {self.package.name}"
