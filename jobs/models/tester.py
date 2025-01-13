from users.models import Employee, Designation, Client, Skill, BaseUser
from jobs.models import (
    Shift,
    Job,
    JobSubcategory,
    JobCategory,
    Calendar,
    Slot,
    Booking,
    PackageJob,
    PackageJobHistory,
    Package,
    Plan,
    Subscription,
    Discount,
    Attachment,
)


JobSubcategory.objects.get(id=1)
