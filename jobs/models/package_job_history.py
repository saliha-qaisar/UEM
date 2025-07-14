from django.db import models

from users.models.timestamp import Timestamp


class PackageJobHistory(Timestamp):
    """
    Model to represent history of a specific package offer
    """

    package_job = models.ForeignKey(
        "PackageJob", related_name="packageJobHistory", on_delete=models.CASCADE
    )
    count = models.IntegerField(default=0)
    date = models.DateField(auto_now_add=True)
    subscription = models.ForeignKey(
        "Subscription", related_name="packageJobHistory", on_delete=models.CASCADE
    )

    def __str__(self):
        return f"{self.subscription} - {self.date} - {self.package_job}"
