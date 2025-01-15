from django.contrib import admin
from .models import (
    Shift,
    Calendar,
    JobCategory,
    JobSubcategory,
    Slot,
    Job,
    Booking,
    PackageJob,
    PackageJobHistory,
    Package,
    Plan,
    Subscription,
    Discount,
    Attachment,
)


admin.site.register(Calendar)
admin.site.register(Shift)
admin.site.register(JobCategory)
admin.site.register(JobSubcategory)
admin.site.register(Slot)
admin.site.register(Job)
admin.site.register(Booking)
admin.site.register(PackageJob)
admin.site.register(Package)
admin.site.register(Plan)
admin.site.register(PackageJobHistory)
admin.site.register(Subscription)
admin.site.register(Discount)
admin.site.register(Attachment)
