from django.db import models

from jobs.enums import FIX_PACKAGE_TYPE_CHOICES, FixPackageType
from users.models.timestamp import Timestamp


class Package(Timestamp):
    """
    Model to represent package offered by specific subscription.
    Type represents custom/pre-defined package.
    Fixed subscriptions will always have pre-defined type of package
    On-Demand Subscriptions can be sub-divided into pre-defined or custom.
    """

    type = models.CharField(
        choices=FIX_PACKAGE_TYPE_CHOICES, default=FixPackageType.PRE_DEFINED.value
    )
    name = models.CharField(max_length=250)

    def __str__(self):
        return f"Package {self.name} of {self.type}"
