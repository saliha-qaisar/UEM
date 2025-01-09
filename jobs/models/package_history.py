from django.db import models
from users.models import Timestamp


class PackageHistory(Timestamp):
    """
    Model to represent history of a specific package offer
    """

    services = models.ForeignKey(
        "Service", related_name="packageHistory", on_delete=models.CASCADE
    )
    count = models.IntegerField(default=0)
    date = models.DateField(auto_now_add=True)
    subscriber = models.ForeignKey(
        "Subscriber", related_name="packageHistory", on_delete=models.CASCADE
    )

    def __str__(self):
        return f"{self.subscriber} - {self.date} - {self.services}"
