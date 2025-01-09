from django.db import models
from users.models import Timestamp
from .job_sub_category import JobSubcategory
from jobs.enums import FixPackageType, FIX_PACKAGE_TYPE_CHOICES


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
